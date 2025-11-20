#!/usr/bin/env python3
import sys
import json
import os
from collections import Counter
from tree_sitter import Parser, Language
import tree_sitter_tolk

def extract_tokens(node, source_bytes):
    tokens = []
    if node.child_count == 0:
        token = source_bytes[node.start_byte:node.end_byte].decode('utf-8', errors='ignore')
        if token.strip():
            tokens.append(token)
    else:
        for child in node.children:
            tokens.extend(extract_tokens(child, source_bytes))
    return tokens

def main():
    if len(sys.argv) < 2:
        print("Usage: python count_tokens.py <filepath|directory>", file=sys.stderr)
        sys.exit(1)
    
    input_path = sys.argv[1]
    
    if os.path.isdir(input_path):
        tolk_files = []
        for root, dirs, files in os.walk(input_path):
            for f in files:
                if f.endswith('.tolk'):
                    tolk_files.append(os.path.join(root, f))
        if not tolk_files:
            print("No .tolk files found", file=sys.stderr)
            sys.exit(1)
        source_bytes = b'\n'.join(open(f, 'rb').read() for f in sorted(tolk_files))
    else:
        with open(input_path, 'rb') as f:
            source_bytes = f.read()
    
    lang = Language(tree_sitter_tolk.language())
    parser = Parser()
    parser.language = lang
    
    tree = parser.parse(source_bytes)
    tokens = extract_tokens(tree.root_node, source_bytes)
    
    filtered = [t for t in tokens if all(c.isalnum() or c in '._' for c in t) and not t.isdigit()]
    
    counter = Counter(filtered)
    top_100 = [token for token, _ in counter.most_common(100)]
    
    print(json.dumps(top_100))

if __name__ == '__main__':
    main()

