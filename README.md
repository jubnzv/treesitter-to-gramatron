# Tree-sitter to Gramatron helpers
Scripts to simplify generating a quality Gramatron grammar from a tree-sitter grammar.

This simplifies the bootstrapping of the grammar-aware fuzzer for a new language.

## Description
Gramatron is a grammar-aware mutator [available](https://github.com/AFLplusplus/AFLplusplus//blob/35564b2e75e1d58a0dd59b2cd6e485b01254cb14/custom_mutators/gramatron/README.md#L1) in recent versions of AFL++. It enables efficient grammar-aware parsing, see details in the [paper](https://nebelwelt.net/files/21ISSTA.pdf).

By default Gramatron accepts .json grammar descriptions and ANTLR .g4 grammars.

Tree-sitter grammars cannot be converted as-is, because Gramatron internally converts CNF->GNF->grammar automaton using worklist algorithms. This requires having a grammar file in a format simpler than tree-sitter uses.

These scripts simplify the workflow of generating such a grammar from tree-sitter to enable fuzzing setup for a new language with a tree-sitter grammar present.

## Usage

### 1. Grammar generation
Generate a tree-sitter grammar from the grammar.json file produced by tree-sitter:
```
python3 treesitter-to-gramatron.py <grammar.json>
```

Then, manually check the generated grammar. In some cases you want to manually remove cycles and simplify the grammar in order to ensure the Gramatron preprocessing will terminate until the universe dies.

### 2. Improving identifiers used in grammar
There is a frequency count script that uses a tree-sitter grammar to find the most common lexemes to be used in your Gramatron grammar.

The default Gramatron grammars use that approach: they have lots of identifiers including keywords to be used as identifiers in the program. An example is the [ruby grammar](https://github.com/AFLplusplus/AFLplusplus//blob/35564b2e75e1d58a0dd59b2cd6e485b01254cb14/custom_mutators/gramatron/grammars/ruby/source.json#L7).

To use it, copy the directory with your grammar including the bindings and run the following:
```
python3 identifiers-generator.py /path/to/target-language/sources
```

As a result, it outputs the JSON array that should be manually added to the generated grammar.

### 3. Run the fuzzing campaign
To use the generated grammar json follow the instructions in the AFL++ Gramatron mutator: https://github.com/AFLplusplus/AFLplusplus//blob/35564b2e75e1d58a0dd59b2cd6e485b01254cb14/custom_mutators/gramatron/README.md
