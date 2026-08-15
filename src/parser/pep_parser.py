"""
Custom RST parser for PEP documents.
"""

from dataclasses import dataclass, field
from typing import List, Dict
import re

@dataclass
class PEPDocument:
    """Parsed representation of a Python Enhancement Proposal."""
    pep_number: int
    title: str
    authors: List[str]
    status: str
    pep_type: str
    python_version: str
    created_date: str
    replaces: List[int]
    superseded_by: List[int]
    requires: List[int]
    resolution: str
    sections: Dict[str, str] = field(default_factory=dict)
    cross_references: List[int] = field(default_factory=list)

def _parse_list(value: str) -> List[int]:
    if not value:
        return []
    # Find all integers in the string
    return [int(x) for x in re.findall(r'\d+', value)]

def parse_pep(content: str) -> PEPDocument:
    """
    Parses the RFC 822 header block and standard RST sections from a PEP.
    Also extracts cross-referenced PEP numbers anywhere in the text.
    """
    lines = content.split('\n')
    headers = {}
    
    # 1. Parse Headers
    header_regex = re.compile(r'^([\w\-]+):\s*(.*)')
    current_key = None
    
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            # End of headers
            idx += 1
            break
            
        # Stop if we hit an RST overline/underline title 
        if set(line.strip()) <= set("=-~^") and len(line.strip()) > 3:
            # We likely went too far, let's step back
            if idx > 0:
                idx -= 1
            break
            
        match = header_regex.match(line)
        if match:
            current_key = match.group(1).lower()
            headers[current_key] = match.group(2).strip()
        elif current_key and line.startswith(' '):
            # Continuation line
            headers[current_key] += ' ' + line.strip()
            
        idx += 1

    pep_number = int(headers.get('pep', 0))
    title = headers.get('title', '')
    
    # Author might have multiple lines or emails
    authors_raw = headers.get('author', '')
    authors = [a.strip() for a in authors_raw.split(',') if a.strip()]
    
    status = headers.get('status', '')
    pep_type = headers.get('type', '')
    python_version = headers.get('python-version', '')
    created_date = headers.get('created', '')
    
    replaces = _parse_list(headers.get('replaces', ''))
    superseded_by = _parse_list(headers.get('superseded-by', ''))
    requires = _parse_list(headers.get('requires', ''))
    resolution = headers.get('resolution', '')

    # 2. Extract sections
    sections = {}
    current_section = None
    section_content = []
    
    # Simple heuristic to detect section headings
    # Typical RST heading:
    # Heading Title
    # =============
    while idx < len(lines):
        line = lines[idx]
        
        # Look ahead to see if the next line is an underline
        if idx + 1 < len(lines):
            next_line = lines[idx + 1].strip()
            # If the next line is all punctuation and same length as current line text
            if len(next_line) >= 3 and set(next_line) <= set("=-~^'*`\"+.") and len(next_line) >= len(line.strip()):
                # It's a heading!
                if current_section:
                    sections[current_section] = '\n'.join(section_content).strip()
                
                current_section = line.strip()
                section_content = []
                idx += 2 # Skip heading and underline
                continue
                
        if current_section:
            section_content.append(line)
            
        idx += 1

    if current_section:
        sections[current_section] = '\n'.join(section_content).strip()

    # 3. Extract cross-references
    # Regex patterns like 'PEP XXX', 'PEP-XXX', ':pep:`XXX`', 'pep-XXXX'
    cross_refs_set = set()
    ref_pattern = re.compile(r'(?i)(?:pep[- ]|:pep:`?)0*(\d{1,4})')
    
    for match in ref_pattern.finditer(content):
        try:
            ref_num = int(match.group(1))
            if ref_num != pep_number:  # exclude self-references
                cross_refs_set.add(ref_num)
        except ValueError:
            pass

    return PEPDocument(
        pep_number=pep_number,
        title=title,
        authors=authors,
        status=status,
        pep_type=pep_type,
        python_version=python_version,
        created_date=created_date,
        replaces=replaces,
        superseded_by=superseded_by,
        requires=requires,
        resolution=resolution,
        sections=sections,
        cross_references=list(cross_refs_set)
    )
