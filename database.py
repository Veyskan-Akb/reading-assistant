import sqlite3

def connect(db_path="reading_assistant.db"):
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row  # This allows us to access columns by name
    connection.execute("PRAGMA foreign_keys = ON") # Enable foreign key constraints
    return connection

def create_tables(connection):
    cursor = connection.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notebooks(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        created_at TEXT NOT NULL           
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        notebook_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        pdf_path TEXT NOT NULL,
        created_at TEXT NOT NULL,
        overall_cefr TEXT,
        FOREIGN KEY (notebook_id) REFERENCES notebooks(id)  
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER NOT NULL,
        page_number INTEGER NOT NULL,
        FOREIGN KEY (book_id) REFERENCES books(id)
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        page_id INTEGER NOT NULL,
        title TEXT,
        content TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(page_id) REFERENCES pages(id)
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chunk_lookups(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        page_id INTEGER NOT NULL,
        keyword TEXT NOT NULL,
        suggestion TEXT NOT NULL,
        FOREIGN KEY(page_id) REFERENCES pages(id)
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS vocab_entries(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        page_id INTEGER NOT NULL,
        word TEXT NOT NULL,
        lemma TEXT NOT NULL,
        pos TEXT NOT NULL,
        gender TEXT,
        number TEXT,
        tense TEXT,
        cefr TEXT,
        is_known INTEGER NOT NULL DEFAULT 0 CHECK(is_known IN (0,1)),
        user_note TEXT,
        FOREIGN KEY(page_id) REFERENCES pages(id)
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS free_notes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        notebook_id INTEGER NOT NULL,
        title TEXT,
        content TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(notebook_id) REFERENCES notebooks(id)
        )
    """)

    connection.commit()


def save_notebook(connection, name, created_at):
    cursor = connection.cursor()
    cursor.execute(
    "INSERT INTO notebooks(name, created_at) VALUES (?, ?)",
    (name, created_at)
    )
    connection.commit()
    return cursor.lastrowid

def save_book(connection, notebook_id, title, pdf_path, created_at, overall_cefr= None): # We don't know the overall level until after processing all pages, so it's fine to save the book first with NULL and update it later
    cursor = connection.cursor()
    cursor.execute(
    "INSERT INTO books(notebook_id, title, pdf_path, created_at, overall_cefr) VALUES (?, ?, ?, ?, ?)",
    (notebook_id, title, pdf_path, created_at, overall_cefr)
    )
    connection.commit()
    return cursor.lastrowid

def save_page(connection, book_id, page_number):
    cursor = connection.cursor()
    cursor.execute(
    "INSERT INTO pages(book_id, page_number) VALUES (?, ?)",
    (book_id, page_number)
    )
    connection.commit()
    return cursor.lastrowid

def save_note(connection, page_id, content, created_at, updated_at, title= None): # Title is optional because the user might not add one
    cursor = connection.cursor()
    cursor.execute(
    "INSERT INTO notes(page_id, title, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
    (page_id, title, content, created_at, updated_at)
    )
    connection.commit()
    return cursor.lastrowid

# This function returns nothing
def save_chunk_lookups(connection, page_id, chunk_lookup): # chunk_lookup is a dict with 'keyword' and 'suggestion' keys
    cursor = connection.cursor()
    for keyword, suggestions in chunk_lookup.items():
        for suggestion in suggestions:
            cursor.execute(
            "INSERT INTO chunk_lookups(page_id, keyword, suggestion) VALUES (?, ?, ?)",
            (page_id, keyword, suggestion)
            )
    connection.commit()

def save_vocab_entries(connection, page_id, vocab_entries): # This function returns nothing because it just saves a list of vocab entries to the database, it doesn't need to return any ID or value
    cursor = connection.cursor()
    for entry in vocab_entries:
        cursor.execute(
        "INSERT INTO vocab_entries(page_id, word, lemma, pos, gender, number, tense, cefr, is_known, user_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (page_id, entry['word'], entry['lemma'], entry['pos'], entry.get('gender'), entry.get('number'), entry.get('tense'), entry.get('cefr'), 0, None)
        )
    connection.commit()

def save_free_note(connection, notebook_id, content, created_at, updated_at, title = None):
    cursor = connection.cursor()
    cursor.execute(
    "INSERT INTO free_notes(notebook_id, title, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
    (notebook_id, title, content, created_at, updated_at)
    )
    connection.commit()
    return cursor.lastrowid



def get_page_vocab_entries(connection, page_id):
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM vocab_entries WHERE page_id = ?", # ? placeholder for page_id — same injection prevention rule applies
    (page_id,) # The comma is necessary to make it a tuple, even if there's only one element
    )
    return cursor.fetchall()

def get_page_vocab_by_cefr(connection, page_id, cefr_level): # This function will return all vocab entries for a given page that match the specified CEFR level
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM vocab_entries WHERE page_id = ? AND cefr = ?",
    (page_id, cefr_level)
    )
    return cursor.fetchall()

def get_unknown_words_by_page(connection, page_id):
    cursor = connection.cursor()
    cursor.execute(
        "SELECT * FROM vocab_entries WHERE page_id = ? AND is_known = 0",
        (page_id,)
    )
    return cursor.fetchall()

def get_chunk_suggestions(connection, page_id, keyword): # This function will return all chunk suggestions for a given page and keyword
    cursor = connection.cursor()
    cursor.execute(
    "SELECT suggestion FROM chunk_lookups WHERE page_id = ? AND keyword = ?",
    (page_id, keyword)
    )
    rows = cursor.fetchall()
    return [row['suggestion'] for row in rows]

def get_book_pages(connection, book_id): # This function will return all pages for a given book
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM pages WHERE book_id = ?",
    (book_id,)
    )
    return cursor.fetchall()

def get_book_by_path(connection, pdf_path):
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM books WHERE pdf_path = ?", (pdf_path,))
    return cursor.fetchone()     # None if not imported yet

def get_notebooks(connection): # This function will return all notebooks
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM notebooks"
    )
    return cursor.fetchall()

def get_book_vocab(connection, book_id): # This function will return all vocab entries for a given book by joining the pages and vocab_entries tables
    cursor = connection.cursor()
    cursor.execute(
    """
    SELECT ve.* FROM vocab_entries ve
    JOIN pages p ON ve.page_id = p.id
    WHERE p.book_id = ?
    """,
    (book_id,)
    )
    return cursor.fetchall()

def get_notes(connection, page_id):
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM notes WHERE page_id = ?",
    (page_id,)
    )
    return cursor.fetchall()

def get_books_by_notebook(connection, notebook_id):
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM books WHERE notebook_id = ?",
    (notebook_id,)
    )
    return cursor.fetchall()

def get_free_notes(connection, notebook_id):
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM free_notes WHERE notebook_id = ?",
    (notebook_id,)
    )
    return cursor.fetchall()

def get_word_from_page(connection, page_id, search_term):
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM vocab_entries WHERE page_id = ? AND (word = ? OR lemma = ?)", # This allows the user to look up a word using either the surface form or the lemma
    (page_id, search_term, search_term)
    )
    return cursor.fetchone() # We use fetchone here because we expect only one result, since the same word/lemma shouldn't appear multiple times on the same page. If it does, we can handle that as an edge case later.

def get_untitled_count(connection, page_id): # This function will return the count of untitled notes for a given page. It can be used to generate unique titles for new notes, e.g., "Untitled Note 1", "Untitled Note 2", etc.
    cursor = connection.cursor()
    cursor.execute(
    "SELECT COUNT(*) AS count FROM notes WHERE page_id = ? AND title LIKE 'Untitled%'",
    (page_id,)
    )
    return cursor.fetchone()['count'] # We use fetchone here because we expect only one result, which is the count of untitled notes. The result is a dictionary-like object, so we can access the count using ['count'].

def get_untitled_free_note_count(connection, notebook_id): # This function will return the count of untitled free notes for a given notebook. It can be used to generate unique titles for new free notes, e.g., "Untitled Note 1", "Untitled Note 2", etc.
    cursor = connection.cursor()
    cursor.execute(
    "SELECT COUNT(*) AS count FROM free_notes WHERE notebook_id = ? AND title LIKE 'Untitled%'",
    (notebook_id,)
    )
    return cursor.fetchone()['count']

def get_all_books(connection):
    cursor = connection.cursor()
    cursor.execute(
    "SELECT * FROM books"
    )
    return cursor.fetchall()



def update_overall_cefr(connection, book_id, overall_cefr): # This function will update the overall CEFR level for a given book after processing all pages
    cursor = connection.cursor()
    cursor.execute(
    "UPDATE books SET overall_cefr = ? WHERE id = ?",
    (overall_cefr, book_id)
    )
    connection.commit()

def update_is_known(connection, vocab_entry_id, value): # This function will update the is_known status of a vocab entry when the user marks it as known or unknown
    cursor = connection.cursor()
    cursor.execute(
    "UPDATE vocab_entries SET is_known = ? WHERE id = ?",
    (value, vocab_entry_id)
    )
    connection.commit()

def update_note(connection, note_id, content, updated_at, title = None):
    cursor = connection.cursor()
    cursor.execute(
    "UPDATE notes SET content = ?, title = ?, updated_at = ? WHERE id = ?",
    (content, title, updated_at, note_id)
    )
    connection.commit()

def update_user_note(connection, vocab_entry_id, note):
    cursor = connection.cursor()
    cursor.execute(
    "UPDATE vocab_entries SET user_note = ? WHERE id = ?",
    (note, vocab_entry_id)
    )
    connection.commit()

def update_free_note(connection, free_note_id, content, updated_at, title = None):
    cursor = connection.cursor()
    cursor.execute(
    "UPDATE free_notes SET content = ?, title = ?, updated_at = ? WHERE id = ?",
    (content, title, updated_at, free_note_id)
    )
    connection.commit()

def delete_note(connection, note_id):
    cursor = connection.cursor()
    cursor.execute(
    "DELETE FROM notes WHERE id = ?",
    (note_id,)
    )
    connection.commit()

def delete_free_note(connection, free_note_id):
    cursor = connection.cursor()
    cursor.execute(
    "DELETE FROM free_notes WHERE id = ?",
    (free_note_id,)
    )
    connection.commit()

def delete_book(connection, book_id):
    cursor = connection.cursor()
    page_ids = "SELECT id FROM pages WHERE book_id = ?"
    for table in ("notes", "vocab_entries", "chunk_lookups"):
        cursor.execute(f"DELETE FROM {table} WHERE page_id IN ({page_ids})", (book_id,))
    cursor.execute("DELETE FROM pages WHERE book_id = ?", (book_id,))
    cursor.execute("DELETE FROM books WHERE id = ?", (book_id,))
    connection.commit()

def delete_notebook(connection, notebook_id): # It only works on a notebook with no books and no free notes, because the foreign keys block it otherwise. That’s fine for the failed-import cleanup, since the notebook is brand new. If you later add a “delete notebook” option for users, you’ll need to delete its books (with delete_book) and its free_notes first.
    cursor = connection.cursor()
    cursor.execute("DELETE FROM notebooks WHERE id = ?", (notebook_id,))
    connection.commit()



