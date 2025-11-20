#!/usr/bin/env python3
import json
import sys
import re
from collections import defaultdict, deque
from typing import Any, Dict, List, Set


def parse_grammar_json(file_path: str) -> Dict[str, Any]:
    with open(file_path, 'r') as f:
        data = json.load(f)
    return data


# Simplifies regex patterns to concrete examples
def generate_concrete_examples(pattern: str, max_examples: int = 15) -> List[str]:
    examples = []
    if re.search(r'[a-zA-Z]-[a-zA-Z]', pattern) or re.search(r'[a-zA-Z]_[a-zA-Z]', pattern):
        if re.search(r'[0-9]', pattern) or '0-9' in pattern:
            # alphanumeric identifiers
            examples.extend(["'foo'", "'bar'", "'test'", "'x'", "'test123'", "'foo42'", "'bar1'", "'x99'"])
        else:
            # alphabetic only identifiers
            examples.extend(["'foo'", "'bar'", "'test'", "'x'", "'abc'", "'xyz'", "'name'", "'value'"])
        examples = list(dict.fromkeys(examples))
        return examples[:max_examples]
    has_alpha = bool(re.search(r'[a-zA-Z]', pattern) or 'a-z' in pattern.lower() or 'A-Z' in pattern)
    has_digit = bool(re.search(r'[0-9]', pattern) or '\\d' in pattern or r'\d' in pattern or '[0-9]' in pattern or '0-9' in pattern)
    has_underscore = '_' in pattern
    has_word_char = '\\w' in pattern or r'\w' in pattern
    
    is_identifier_like = False
    if has_word_char:
        is_identifier_like = True
    elif has_alpha:
        if re.search(r'\[[^\]]*[a-zA-Z]', pattern) or re.search(r'\[[^\]]*[a-zA-Z][^\]]*[0-9_]', pattern):
            is_identifier_like = True
        elif re.search(r'[a-zA-Z]-[a-zA-Z]', pattern) or (has_alpha and (has_underscore or has_digit)):
            is_identifier_like = True
    if is_identifier_like:
        if has_digit:
            examples.extend(["'foo'", "'bar'", "'test'", "'x'", "'test123'", "'foo42'", "'bar1'", "'x99'"])
        else:
            examples.extend(["'foo'", "'bar'", "'test'", "'x'", "'abc'", "'xyz'", "'name'", "'value'"])
        examples = list(dict.fromkeys(examples))
        return examples[:max_examples]
    
    literal_matches = re.findall(r'["\']([^"\']+)["\']', pattern)
    for lit in literal_matches:
        if re.search(r'[a-zA-Z]-[a-zA-Z0-9]', lit) or re.search(r'[0-9]-[0-9]', lit) or re.search(r'[a-zA-Z]_[a-zA-Z0-9]', lit):
            if re.search(r'[0-9]', lit) or '0-9' in lit:
                examples.extend(["'foo'", "'bar'", "'test123'", "'foo42'"])
            else:
                examples.extend(["'foo'", "'bar'", "'test'", "'x'"])
        else:
            examples.append(f"'{lit}'")
    
    # Handle character classes and escapes
    if '\\d' in pattern or '[0-9]' in pattern or r'\d' in pattern:
        examples.extend(["'0'", "'1'", "'42'", "'100'", "'999'"])
    if '\\w' in pattern or '[a-zA-Z]' in pattern or r'\w' in pattern:
        examples.extend(["'a'", "'foo'", "'bar'", "'test'", "'x'"])
    if '\\s' in pattern or r'\s' in pattern:
        examples.extend(["' '", "'\\n'", "'\\t'"])
    if '\\S' in pattern or r'\S' in pattern:
        examples.extend(["'a'", "'foo'", "'1'"])
    if '\\D' in pattern or r'\D' in pattern:
        examples.extend(["'a'", "'foo'", "'bar'"])
    
    # Handle alternation
    if '|' in pattern:
        for part in pattern.split('|')[:5]:
            part = part.strip().strip('()[]{}')
            if part and not part.startswith('\\'):
                # Skip if it looks like a regex pattern
                if not (re.search(r'[a-zA-Z]-[a-zA-Z0-9]', part) or re.search(r'[0-9]-[0-9]', part)):
                    clean_part = re.sub(r'[.*+?^${}()|[\]\\]', '', part)
                    if clean_part:
                        examples.append(f"'{clean_part}'")
    
    range_match = re.search(r'\[([^\]]+)\]', pattern)
    if range_match:
        range_content = range_match.group(1)
        if '0-9' in range_content:
            examples.extend(["'0'", "'5'", "'9'"])
        if 'a-z' in range_content or 'A-Z' in range_content:
            examples.extend(["'a'", "'m'", "'z'"])
    
    if not examples:
        # Fallback to common examples
        if has_digit:
            examples.extend(["'0'", "'1'", "'42'"])
        if has_alpha:
            examples.extend(["'a'", "'foo'", "'bar'"])
        if not examples:
            examples.extend(["'a'", "'foo'", "'1'", "'x'", "'test'"])
    
    examples = list(dict.fromkeys(examples))
    if not examples:
        examples = ["'x'", "'1'", "'foo'"]
    return examples[:max_examples]


# Flattens complex tree-sitter constructs
def flatten_construct(
    construct: Any,
    rules: Dict[str, Any],
    gramatron_rules: Dict[str, List[str]],
    rule_name: str = None,
    counter: Dict[str, int] = None
) -> List[str]:
    if counter is None:
        counter = defaultdict(int)
    if isinstance(construct, dict):
        construct_type = construct.get('type', '')
        if construct_type == 'SYMBOL':
            symbol_name = construct.get('name', '')
            if symbol_name:
                return [symbol_name.upper()]
            return []
        elif construct_type == 'CHOICE':
            members = construct.get('members', [])
            productions = []
            for member in members:
                member_prods = flatten_construct(
                    member, rules, gramatron_rules, rule_name, counter)
                productions.extend(member_prods)
            return productions
        elif construct_type == 'SEQ':
            members = construct.get('members', [])
            if not members:
                return []
            member_prods = [flatten_construct(
                m, rules, gramatron_rules, rule_name, counter) for m in members]
            member_prods = [prods[:5] for prods in member_prods if prods]
            if not member_prods:
                return []
            result = [[p] for p in member_prods[0]]
            max_intermediate = 20
            for next_prods in member_prods[1:]:
                new_result = []
                for prev_list in result[:max_intermediate]:
                    for next_prod in next_prods[:3]:
                        new_result.append(prev_list + [next_prod])
                result = new_result[:max_intermediate]
            productions = [' '.join(p).strip() for p in result[:15]]
            productions = [re.sub(r'\s+', ' ', p).strip()
                           for p in productions if p]
            return productions
        elif construct_type == 'REPEAT':
            content = construct.get('content')
            if not content:
                return [""]
            content_prods = flatten_construct(
                content, rules, gramatron_rules, rule_name, counter)
            if not content_prods:
                return [""]
            result = [""]
            result.extend(content_prods)
            for prod1 in content_prods[:3]:
                for prod2 in content_prods[:3]:
                    combined = f"{prod1} {prod2}".strip()
                    if combined:
                        result.append(combined)
            result = [re.sub(r'\s+', ' ', str(p)).strip()
                      for p in result if p and str(p).strip()]
            return result[:10]
        elif construct_type == 'REPEAT1':
            content = construct.get('content')
            if not content:
                return []
            content_prods = flatten_construct(
                content, rules, gramatron_rules, rule_name, counter)
            if not content_prods:
                return []
            result = list(content_prods)
            for prod1 in content_prods[:3]:
                for prod2 in content_prods[:3]:
                    combined = f"{prod1} {prod2}".strip()
                    if combined:
                        result.append(combined)
            result = [re.sub(r'\s+', ' ', str(p)).strip()
                      for p in result if p and str(p).strip()]
            return result[:10]
        elif construct_type == 'OPTIONAL':
            content = construct.get('content')
            if not content:
                return []
            content_prods = flatten_construct(
                content, rules, gramatron_rules, rule_name, counter)
            result = [""]
            result.extend(content_prods)
            return result
        elif construct_type == 'STRING':
            value = construct.get('value', '')
            escaped = value.replace("'", "\\'")
            return [f"'{escaped}'"]
        elif construct_type == 'PATTERN':
            value = construct.get('value', '')
            examples = generate_concrete_examples(value)
            return examples
        elif construct_type in ('PREC', 'PREC_LEFT', 'PREC_RIGHT'):
            content = construct.get('content')
            if content:
                return flatten_construct(content, rules, gramatron_rules, rule_name, counter)
            return []
        elif construct_type == 'FIELD':
            content = construct.get('content')
            if content:
                return flatten_construct(content, rules, gramatron_rules, rule_name, counter)
            return []
        elif construct_type == 'ALIAS':
            content = construct.get('content')
            if content:
                return flatten_construct(content, rules, gramatron_rules, rule_name, counter)
            value = construct.get('value', '')
            if value:
                escaped = value.replace("'", "\\'")
                return [f"'{escaped}'"]
            return []
        elif construct_type == 'TOKEN':
            content = construct.get('content')
            if content:
                return flatten_construct(content, rules, gramatron_rules, rule_name, counter)
            return []
        elif construct_type == 'BLANK':
            return [""]
        elif construct_type == 'PREC_DYNAMIC':
            content = construct.get('content')
            if content:
                return flatten_construct(content, rules, gramatron_rules, rule_name, counter)
            return []
        else:
            if 'content' in construct:
                return flatten_construct(construct['content'], rules, gramatron_rules, rule_name, counter)
            if 'value' in construct:
                value = str(construct['value'])
                escaped = value.replace("'", "\\'")
                return [f"'{escaped}'"]
            return []
    elif isinstance(construct, str):
        if construct in rules:
            return [construct.upper()]
        escaped = construct.replace("'", "\\'")
        return [f"'{escaped}'"]
    elif isinstance(construct, list):
        if not construct:
            return []
        member_prods = [flatten_construct(
            m, rules, gramatron_rules, rule_name, counter) for m in construct]
        member_prods = [prods[:5] for prods in member_prods if prods]
        if not member_prods:
            return []
        result = [[p] for p in member_prods[0]]
        max_intermediate = 20
        for next_prods in member_prods[1:]:
            new_result = []
            for prev_list in result[:max_intermediate]:
                for next_prod in next_prods[:3]:
                    new_result.append(prev_list + [next_prod])
            result = new_result[:max_intermediate]
        productions = [' '.join(p).strip() for p in result[:15]]
        productions = [re.sub(r'\s+', ' ', p).strip()
                       for p in productions if p]
        return productions
    return []


def build_dependency_graph(rules: Dict[str, Any]) -> Dict[str, Set[str]]:
    graph = defaultdict(set)
    def extract_symbols(construct: Any) -> Set[str]:
        symbols = set()
        if isinstance(construct, dict):
            construct_type = construct.get('type', '')
            if construct_type == 'SYMBOL':
                symbol_name = construct.get('name', '')
                if symbol_name:
                    symbols.add(symbol_name)
            for key, value in construct.items():
                if key == 'type':
                    continue
                if isinstance(value, (dict, list)):
                    symbols.update(extract_symbols(value))
                elif isinstance(value, str) and key == 'name':
                    symbols.add(value)
        elif isinstance(construct, list):
            for item in construct:
                symbols.update(extract_symbols(item))
        return symbols
    for rule_name, rule_def in rules.items():
        refs = extract_symbols(rule_def)
        graph[rule_name] = refs
    return graph


def compute_descendants(graph: Dict[str, Set[str]], start: str) -> Set[str]:
    visited = set()
    queue = deque([start])
    visited.add(start)
    while queue:
        node = queue.popleft()
        for neighbor in graph.get(node, set()):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    visited.discard(start)
    return visited


def detect_start_symbol(rules: Dict[str, Any]) -> str:
    if not rules:
        return None
    graph = build_dependency_graph(rules)
    max_descendants = -1
    start_symbol = None
    for rule_name in rules.keys():
        descendants = compute_descendants(graph, rule_name)
        num_descendants = len(descendants)
        if num_descendants > max_descendants:
            max_descendants = num_descendants
            start_symbol = rule_name
    return start_symbol


def generate_gramatron(
    rules: Dict[str, Any],
    start_symbol: str = None
) -> Dict[str, List[str]]:
    gramatron_rules = {}
    for rule_name, rule_def in rules.items():
        counter = defaultdict(int)
        productions = flatten_construct(
            rule_def, rules, gramatron_rules, rule_name, counter)
        normalized_name = rule_name.upper()
        productions = [p for p in productions if p is not None]
        productions = [re.sub(r'\s+', ' ', str(p)).strip()
                       for p in productions]
        productions = [p for p in productions if p]
        productions = list(dict.fromkeys(productions))
        if productions:
            gramatron_rules[normalized_name] = productions
    if start_symbol:
        start_upper = start_symbol.upper()
        if start_upper in gramatron_rules:
            gramatron_rules['PROGRAM'] = gramatron_rules[start_upper]
    return gramatron_rules


def build_gramatron_usage_graph(grammar: Dict[str, List[str]]) -> Dict[str, Set[str]]:
    graph = defaultdict(set)
    for rule_name, productions in grammar.items():
        for production in productions:
            tokens = production.split()
            for token in tokens:
                if token.isupper() and not (token.startswith("'") and token.endswith("'")):
                    graph[rule_name].add(token)
    return graph


def is_recursive(grammar: Dict[str, List[str]], rule_name: str, graph: Dict[str, Set[str]]) -> bool:
    if rule_name in graph.get(rule_name, set()):
        return True
    visited = set()
    def dfs(node: str, start: str) -> bool:
        if node == start and len(visited) > 0:
            return True
        if node in visited:
            return False
        visited.add(node)
        for neighbor in graph.get(node, set()):
            if neighbor in grammar and dfs(neighbor, start):
                return True
        visited.remove(node)
        return False
    for neighbor in graph.get(rule_name, set()):
        if neighbor in grammar:
            visited.clear()
            visited.add(rule_name)
            if dfs(neighbor, rule_name):
                return True
    return False


def flatten_gramatron_grammar(grammar: Dict[str, List[str]]) -> Dict[str, List[str]]:
    if not grammar:
        return grammar
    result = grammar.copy()
    max_iterations = len(result) * 3
    iteration = 0
    while iteration < max_iterations:
        iteration += 1
        made_progress = False
        graph = build_gramatron_usage_graph(result)
        recursive_rules = set()
        for rule_name in result.keys():
            if is_recursive(result, rule_name, graph):
                recursive_rules.add(rule_name)
        usage_count = defaultdict(int)
        usage_locations = defaultdict(list)
        for rule_name, productions in result.items():
            for production in productions:
                tokens = production.split()
                for token in tokens:
                    if token in result and token != rule_name:
                        usage_count[token] += 1
                        usage_locations[token].append((rule_name, production))
        for rule_name in list(result.keys()):
            if rule_name in recursive_rules:
                continue
            if usage_count[rule_name] != 1:
                continue
            if rule_name not in usage_locations:
                continue
            target_rule, target_production = usage_locations[rule_name][0]
            if target_rule == rule_name:
                continue
            rule_productions = result.get(rule_name, [])
            if not rule_productions:
                continue
            new_productions = []
            for production in result[target_rule]:
                if production == target_production:
                    for rule_prod in rule_productions:
                        new_prod = production.replace(rule_name, rule_prod)
                        new_prod = re.sub(r'\s+', ' ', new_prod).strip()
                        if new_prod:
                            new_productions.append(new_prod)
                else:
                    new_productions.append(production)
            if len(new_productions) > 200:
                new_productions = new_productions[:200]
            new_productions = list(dict.fromkeys(new_productions))
            result[target_rule] = new_productions
            if rule_name in result:
                del result[rule_name]
            made_progress = True
            break
        if not made_progress:
            break
    return result


def normalize_variable_lists(grammar: Dict[str, List[str]]) -> Dict[str, List[str]]:
    result = {}
    for rule_name, productions in grammar.items():
        if not productions:
            result[rule_name] = productions
            continue
        normalized_productions = []
        seen_normalized = set()
        for production in productions:
            tokens = production.split()
            normalized_tokens = []
            i = 0
            while i < len(tokens):
                if i + 3 < len(tokens) and tokens[i + 1] == "','" and tokens[i + 3] == "','":
                    first_token = tokens[i]
                    second_token = tokens[i + 2]
                    if first_token == second_token:
                        j = i
                        arg_count = 1
                        while j + 1 < len(tokens):
                            if tokens[j] == first_token and tokens[j + 1] == "','":
                                arg_count += 1
                                j += 2
                            else:
                                break
                        if arg_count >= 3:
                            normalized_tokens.extend(
                                [first_token, "','", first_token, "','"])
                            i = j
                            continue
                normalized_tokens.append(tokens[i])
                i += 1
            normalized_prod = ' '.join(normalized_tokens)
            if normalized_prod not in seen_normalized:
                normalized_productions.append(normalized_prod)
                seen_normalized.add(normalized_prod)
        result[rule_name] = normalized_productions if normalized_productions else productions
    return result


def main():
    input_file = sys.argv[1]
    data = parse_grammar_json(input_file)
    rules = data.get('rules', {})
    start_symbol = detect_start_symbol(rules) or list(rules.keys())[
        0] if rules else None
    gramatron_grammar = generate_gramatron(rules, start_symbol)
    gramatron_grammar = flatten_gramatron_grammar(gramatron_grammar)
    gramatron_grammar = normalize_variable_lists(gramatron_grammar)
    output_json = json.dumps(gramatron_grammar, indent=4, ensure_ascii=False)
    print(output_json)


if __name__ == '__main__':
    main()
