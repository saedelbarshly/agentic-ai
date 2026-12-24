from datetime import datetime
from difflib import get_close_matches
from pathlib import Path
import secrets
import string

# The data folder next to this file, whatever folder you run it from
DATA_DIR = Path(__file__).resolve().parent / "data"


def get_current_time():
    """Get the current local date and time.

    Use this when the user asks what time it is, what today's date is,
    or anything else that depends on the current moment.

    Returns:
        str: The date and time as "DD-MM-YYYY HH:MM AM/PM" (12-hour clock).
    """
    return datetime.now().strftime("%d-%m-%Y %I:%M %p")


def calc_age(birth_date):
    """Calculate a person's age in full years from their birth date.

    Use this when the user gives a birth date and asks how old someone is.

    Args:
        birth_date (str): The birth date as "DD-MM-YYYY", e.g. "25-08-1998".

    Returns:
        int: The age in full years today.

    Raises:
        ValueError: If the date is invalid or in the future.
    """
    born = datetime.strptime(birth_date, "%d-%m-%Y").date()
    today = datetime.now().date()

    if born > today:
        raise ValueError("birth_date cannot be in the future")

    age = today.year - born.year
    # Birthday hasn't come yet this year
    if (today.month, today.day) < (born.month, born.day):
        age -= 1
    return age


def generate_password(length=12):
    """Generate a strong random password.

    Use this when the user asks for a new password. It always contains
    a lowercase letter, an uppercase letter, a digit and a symbol.

    Args:
        length (int): Number of characters, from 8 to 128. Defaults to 12.

    Returns:
        str: The generated password.

    Raises:
        ValueError: If length is not between 8 and 128.
    """
    if not 8 <= length <= 128:
        raise ValueError("length must be between 8 and 128")

    groups = (
        string.ascii_lowercase,
        string.ascii_uppercase,
        string.digits,
        string.punctuation,
    )
    characters = "".join(groups)

    # Try again until every group appears at least once
    while True:
        password = "".join(secrets.choice(characters) for _ in range(length))
        if all(any(char in group for char in password) for group in groups):
            return password


def find_data_file(message):
    """Find which file in the data folder a message mentions.

    The name can be anywhere in the message, and small typos such as
    "project.xt" for "project.txt" are accepted.

    Args:
        message (str): The full message the user typed.

    Returns:
        str | None: The real file name, or None if no data file is mentioned.
    """
    names = {path.name.lower(): path.name for path in DATA_DIR.glob("*.txt")}

    for word in message.lower().split():
        word = word.strip(".,:;!?()'\"`؟،؛")
        # Without a dot it is a normal word, not a file name
        if "." not in word:
            continue
        match = get_close_matches(word, names, n=1, cutoff=0.8)
        if match:
            return names[match[0]]
    return None


def read_txt_files(filename):
    """Read a text file from the data folder.

    Use this when the user asks to read, open or show the contents of a
    .txt file, or asks a question about what is in one.

    Args:
        filename (str): The file name inside the data folder, e.g. "data.txt".

    Returns:
        str: The full text of the file. Empty if the file is empty.

    Raises:
        ValueError: If the file is not a .txt file, is outside the data
            folder, or is not saved as UTF-8.
        FileNotFoundError: If the file does not exist.
    """
    path = (DATA_DIR / filename).resolve()

    # Stops names like "../.env" from reaching files outside the folder
    if not path.is_relative_to(DATA_DIR):
        raise ValueError("filename must be inside the data folder")
    if path.suffix.lower() != ".txt":
        raise ValueError("only .txt files can be read")
    if not path.is_file():
        raise FileNotFoundError(f"'{filename}' was not found in the data folder")

    try:
        # utf-8-sig also drops the hidden mark some Windows editors add
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"'{filename}' is not saved as UTF-8 text") from error
