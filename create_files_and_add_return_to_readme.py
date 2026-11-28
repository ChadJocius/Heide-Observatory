import os
import re

# Define paths
README_FILE = "README.md"
DESCRIPTIONS_DIR = "descriptions"
RETURN_LINK = "\n\n---\n[Return to all exhibits](../README.md)\n"

# Ensure descriptions directory exists
os.makedirs(DESCRIPTIONS_DIR, exist_ok=True)


# Read README.md and find Markdown links
def extract_markdown_links(readme_path):
    """Extracts markdown file links from README.md."""
    with open(readme_path, "r", encoding="utf-8") as file:
        content = file.read()
    return re.findall(r"\[.*?\]\((descriptions/[\w\-_]+\.md)\)", content)


# Process each markdown file
def process_markdown_files(file_paths):
    for file_path in file_paths:
        # Ensure file is in the descriptions directory
        full_path = os.path.join(file_path)

        # Extract file name for header
        file_name = os.path.basename(file_path).replace(".md", "").replace("-", " ").title()

        # Check if file exists
        if not os.path.exists(full_path):
            # Create file with a level-one header
            with open(full_path, "w", encoding="utf-8") as file:
                file.write(f"# {file_name}\n")

        # Append return link if not already there
        with open(full_path, "r+", encoding="utf-8") as file:
            content = file.read()
            if RETURN_LINK.strip() not in content:
                file.write(RETURN_LINK)


# Main execution
if __name__ == "__main__":
    markdown_files = extract_markdown_links(README_FILE)
    process_markdown_files(markdown_files)
    print("Markdown files processed successfully.")
