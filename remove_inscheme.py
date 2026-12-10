from pathlib import Path

# Specify input and output files
input_file = Path("InDevelopment/i14224_skos_clause3.ttl")
output_file = Path("InDevelopment/i14224_skos_clause3_updated.ttl")

# Specify the statement to remove
target = "skos:inScheme vocab:StandardISO14224 ;"

# Read the original file
lines = input_file.read_text(encoding="utf-8").splitlines(keepends=True)

# Remove matching lines
updated_lines = [
    line for line in lines
    if line.strip() != target
]

# Write the updated file
output_file.write_text("".join(updated_lines), encoding="utf-8")

# Report results
removed_count = len(lines) - len(updated_lines)

print(f"Number of lines removed: {removed_count}")
print(f"Updated file saved to: {output_file}")

from rdflib import Graph

g = Graph()
g.parse(str(output_file), format="turtle")

print("Turtle validation successful.")
print(f"Total RDF triples: {len(g)}")