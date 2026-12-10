from pathlib import Path
from rdflib import Graph
from rdflib.plugins.parsers.notation3 import BadSyntax

for path in sorted(Path('InDevelopment').glob('*.ttl')):
    try:
        Graph().parse(path, format='turtle')
        print(f'{path}: OK')
    except BadSyntax as error:
        print(f'\n{path}: {error}')