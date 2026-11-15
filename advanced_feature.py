import argparse
import ipaddress
import json
import math
import sys


from awsip import download_aws_ip_set

def validate_ips(ip_list):
    """Valide une liste d'adresses IP et verifie qu'elles partagent la meme version."""
    if not ip_list:
        raise ValueError("La liste d'adresses IP ne peut pas etre vide.")

    parsed_ips = [ipaddress.ip_address(ip.strip()) for ip in ip_list]
    versions = {ip.version for ip in parsed_ips}
    if len(versions) > 1:
        raise ValueError("Toutes les adresses IP doivent etre de la meme version (IPv4 ou IPv6).")

    return parsed_ips


def _format_network_info(net, base_dict=None):
    """Enrichit un dictionnaire avec les metadonnees du reseau (first_ip, last_ip, ip_count)."""
    result = base_dict.copy() if base_dict else {}
    result['ip_prefix'] = str(net)
    result['prefix_length'] = net.prefixlen
    result['first_ip'] = str(net.network_address)
    result['last_ip'] = str(net.broadcast_address)
    result['ip_count'] = net.num_addresses
    return result


def find_smallest_common_subnet(ip_list):
    """
    Sous-feature 1 :
    Calcule le plus petit sous-reseau CIDR contenant l'ensemble des N adresses IP fournies.
    """
    parsed_ips = validate_ips(ip_list)
    min_ip = min(parsed_ips)
    max_ip = max(parsed_ips)

    diff_bits = (int(min_ip) ^ int(max_ip)).bit_length()
    prefix_len = min_ip.max_prefixlen - diff_bits
    common_net = ipaddress.ip_network(f"{min_ip}/{prefix_len}", strict=False)

    info = _format_network_info(common_net)
    info['input_ips'] = [str(ip) for ip in parsed_ips]
    return info


def find_smallest_aws_subnet_for_ips(aws_ip_range_data, ip_list):
    """
    Sous-feature 2 :
    Trouve la ou les plus petites plages AWS qui contiennent toutes les N adresses IP fournies.
    """
    common_info = find_smallest_common_subnet(ip_list)
    common_net = ipaddress.ip_network(common_info['ip_prefix'])

    matches = []
    for prefix in aws_ip_range_data:
        net = ipaddress.ip_network(prefix['ip_prefix'])
        if net.version == common_net.version and common_net.subnet_of(net):
            matches.append(_format_network_info(net, prefix))

    if not matches:
        return []

    min_size = min(item['ip_count'] for item in matches)
    return [item for item in matches if item['ip_count'] == min_size]


def compute_min_prefix_for_capacity(ip_count, ipv6=False):
    """
    Sous-feature 3 :
    Calcule la longueur de prefixe CIDR maximale (donc le plus petit sous-reseau)
    pouvant contenir au moins `ip_count` adresses IP.
    """
    if ip_count < 1:
        raise ValueError("Le nombre d'adresses IP doit etre superieur ou egal a 1.")

    max_bits = 128 if ipv6 else 32
    host_bits = 0 if ip_count == 1 else math.ceil(math.log2(ip_count))
    if host_bits > max_bits:
        raise ValueError(f"Capacite demandee trop grande pour IPv{6 if ipv6 else 4}.")

    return max_bits - host_bits


def find_smallest_aws_subnet_by_capacity(aws_ip_range_data, min_ip_count, region=None, service=None):
    """
    Sous-feature 4 :
    Trouve la ou les plus petites plages AWS disposant d'au moins N adresses IP,
    avec filtrage optionnel par region et service.
    """
    if min_ip_count < 1:
        raise ValueError("Le nombre minimum d'adresses IP doit etre >= 1.")

    matches = []
    for prefix in aws_ip_range_data:
        if region and prefix.get('region') != region:
            continue
        if service and prefix.get('service') != service:
            continue

        net = ipaddress.ip_network(prefix['ip_prefix'])
        if net.num_addresses >= min_ip_count:
            matches.append(_format_network_info(net, prefix))

    if not matches:
        return []

    min_size = min(item['ip_count'] for item in matches)
    return [item for item in matches if item['ip_count'] == min_size]


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description="Trouve le plus petit sous-reseau contenant N adresses IP (CIDR et plages AWS)."
    )
    parser.add_argument(
        "ips",
        nargs="*",
        help="Liste d'adresses IP a englober dans le plus petit sous-reseau."
    )
    parser.add_argument(
        "--count",
        type=int,
        help="Trouve la plus petite plage AWS contenant au moins N adresses IP."
    )
    parser.add_argument("--region", type=str, default=None, help="Filtrer par region AWS (ex: eu-west-3).")
    parser.add_argument("--service", type=str, default=None, help="Filtrer par service AWS (ex: EC2).")
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Calcule uniquement le plus petit sous-reseau CIDR sans interroger AWS."
    )
    return parser


def main(argv=None):
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.count is not None:
        output = {
            "requested_ip_count": args.count,
            "theoretical_min_ipv4_prefix": f"/{compute_min_prefix_for_capacity(args.count)}",
        }
        if not args.local_only:
            if download_aws_ip_set is None:
                raise RuntimeError("Le module awsip.py est introuvable.")
            aws_data = download_aws_ip_set()
            output["smallest_aws_subnets"] = find_smallest_aws_subnet_by_capacity(
                aws_data, args.count, region=args.region, service=args.service
            )
        sys.stdout.write(json.dumps(output, indent=2) + "\n")
        return

    if not args.ips:
        parser.error("Veuillez fournir au moins une adresse IP ou utiliser --count N.")

    output = {
        "smallest_common_subnet": find_smallest_common_subnet(args.ips)
    }
    if not args.local_only:
        if download_aws_ip_set is None:
            raise RuntimeError("Le module awsip.py est introuvable.")
        aws_data = download_aws_ip_set()
        output["smallest_aws_subnets"] = find_smallest_aws_subnet_for_ips(aws_data, args.ips)

    sys.stdout.write(json.dumps(output, indent=2) + "\n")


if __name__ == '__main__':
    main()
