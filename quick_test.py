import json
from advanced_feature import (
    compute_min_prefix_for_capacity,
    find_smallest_aws_subnet_by_capacity,
    find_smallest_aws_subnet_for_ips,
    find_smallest_common_subnet,
)

# Donnees AWS de test (hors-ligne)
sample_aws_data = [
    {"ip_prefix": "52.94.76.0/22", "region": "eu-west-3", "service": "AMAZON"},
    {"ip_prefix": "52.94.76.0/24", "region": "eu-west-3", "service": "EC2"},
    {"ip_prefix": "52.94.76.0/26", "region": "eu-west-3", "service": "S3"},
    {"ip_prefix": "10.0.0.0/28", "region": "us-east-1", "service": "EC2"},
]

print("--- 1. Plus petit sous-reseau commun pour 3 IPs ---")
ips = ["192.168.1.1", "192.168.1.5", "192.168.1.6"]
print("IPs :", ips)
print(json.dumps(find_smallest_common_subnet(ips), indent=2))

print("\n--- 2. Plus petite plage AWS contenant 2 IPs ---")
aws_ips = ["52.94.76.5", "52.94.76.42"]
print("IPs :", aws_ips)
print(json.dumps(find_smallest_aws_subnet_for_ips(sample_aws_data, aws_ips), indent=2))

print("\n--- 3. Prefixe minimal pour une capacite de N IPs ---")
for n in [1, 10, 50, 256]:
    print(f"N = {n} IPs -> prefixe minimal : /{compute_min_prefix_for_capacity(n)}")

print("\n--- 4. Plus petite plage AWS avec au moins 50 IPs en eu-west-3 ---")
print(json.dumps(find_smallest_aws_subnet_by_capacity(sample_aws_data, 50, region="eu-west-3"), indent=2))
