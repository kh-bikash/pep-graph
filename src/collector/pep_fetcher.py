"""
Module to fetch and cache raw PEP documents from GitHub.
"""

import os
import requests
from typing import List, Dict

CONCURRENCY_PEPS = [255, 342, 380, 3148, 3156, 492, 525, 530, 567, 3153, 554, 684, 703, 654, 678, 3152]

def fetch_pep(pep_number: int, cache_dir: str = 'data/raw_peps') -> str:
    """Fetch a PEP by its number, caching the result locally."""
    os.makedirs(cache_dir, exist_ok=True)
    file_path = os.path.join(cache_dir, f'pep-{pep_number:04d}.rst')
    
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
            
    url = f'https://raw.githubusercontent.com/python/peps/main/peps/pep-{pep_number:04d}.rst'
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        content = response.text
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
            
        return content
    except requests.exceptions.RequestException as e:
        print(f"Error fetching PEP {pep_number}: {e}")
        return ""

def fetch_all_peps(pep_numbers: List[int], cache_dir: str = 'data/raw_peps') -> Dict[int, str]:
    """Fetch all given PEPs, returning a mapping of PEP number to content."""
    pep_contents = {}
    for pep_number in pep_numbers:
        content = fetch_pep(pep_number, cache_dir)
        if content:
            pep_contents[pep_number] = content
    return pep_contents
