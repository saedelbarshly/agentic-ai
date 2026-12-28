from pathlib import Path

# The knowledge folder next to this file, whatever folder you run it from
KNOWLEDGE_DIR = Path(__file__).resolve().parent / "data" / "knowledge"


def load_documents():
    """Load every .txt file from the knowledge folder.

    Only files directly inside data/knowledge are read, not subfolders.

    Returns:
        dict[str, str]: The file name mapped to its full text, e.g.
            {"policy.txt": "Zaytara policies..."}. Empty if the folder is
            missing or has no .txt files.

    Raises:
        UnicodeDecodeError: If a file is not saved as UTF-8.
    """
    documents = {}
    for file in KNOWLEDGE_DIR.glob("*.txt"):
        documents[file.name] = file.read_text(
            encoding="utf-8"
            
        )
    return documents


    
