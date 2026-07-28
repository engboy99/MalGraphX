# update check.py to this
import os

print('Manifest sample:')
with open('data/common_graphs/balanced_family_manifest_v2.txt', 'r') as f:
    lines = f.readlines()
print('Total lines:', len(lines))
print('First 5 lines:')
for line in lines[:5]:
    print(' ', line.strip())