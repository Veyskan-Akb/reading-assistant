from datetime import datetime
from database import (connect, get_notebooks, get_book_pages, get_notes,
                      get_page_vocab_entries, get_unknown_words_by_page,
                      get_chunk_suggestions, get_books_by_notebook, get_word_from_page, get_all_books, get_free_notes, save_free_note, update_free_note, delete_free_note, update_is_known, update_note,
                      update_user_note, save_note, delete_note, get_untitled_count, get_untitled_free_note_count)

CEFR_LABELS = { # For better user experience, to show the CEFR level as a more descriptive label.
                'A1': 'A1 - Beginner',
                'A2': 'A2 - Elementary',
                'B1': 'B1 - Intermediate',
                'B2': 'B2 - Upper-Intermediate',
                'C1': 'C1 - Advanced',
                'C2': 'C2 - Proficient'
            }

def print_separator():
    print("\n" + "=" * 40 + "\n")
  
def get_int_input(prompt):
    while True:
        try:
            return int(input(prompt))
        except ValueError:
            print("Please enter a valid number.")



def word_lookup_actions_menu(connection, page_id, results):
    while True:
        print("\n Options:\n")
        print("1. Add a note to this word")
        print("2. Mark as known")
        print("3. Mark as unknown")
        print("0. Go back")

        choice = get_int_input("\n What do you want to do? ")

        if choice == 0:
            break
        
        elif choice == 1:
            note = input(f" Note for '{results['word']}': ").strip()
            update_user_note(connection, results['id'], note)
            print(f" ✓ Note saved for '{results['word']}': '{note}'")

        elif choice == 2:
            update_is_known(connection, results['id'], 1)
            print(f" ✓ Word '{results['word']}' marked as known.")

        elif choice == 3:
            update_is_known(connection, results['id'], 0)
            print(f" ✓ Word '{results['word']}' marked as unknown.")

def word_lookup_menu(connection, page):
    page_id = page['id']
    while True:
        print_separator()
        word = input(" Enter a word to look up (or press Enter to go back): ").strip().lower()

        if not word:
            break
        
        results = get_word_from_page(connection, page_id, word)

        if results:
            if results['word'] != results['lemma']:
                print(f" Word: {results['word']} (base form: {results['lemma']})")
            else:
                print(f" Word: {results['word']}")
            print(f" POS: {results['pos']}")
            print(f" Gender: {results['gender'] or 'N/A'}")

            cefr = results['cefr']
            cefr_display = CEFR_LABELS.get(cefr, 'Unknown') if cefr else 'Unknown'
            print(f" CEFR level: {cefr_display}") 
            word_lookup_actions_menu(connection, page_id, results)

        else:
            print(f"\n  '{word}' not found on this page.")

def page_notes_menu(connection, page):
    while True: 
        print_separator()
        page_id = page['id']
        page_number = page['page_number']

        print(f"Page {page_number} Notes:\n")
        notes = get_notes(connection, page_id)
        if notes:
            for i, note in enumerate(notes, start=1):
                print(f"   {i}. {note['title']} - (last updated at {note['updated_at']})")
        else: 
            print(" No notes for this page yet.")

        print("\n Options:\n")
        print("1. Add new note")
        print("2. View note")
        print("3. Edit note")
        print("4. Delete note")
        print("0. Go back")

        choice = get_int_input("\n What do you want to do?")

        if choice == 0:
            break
        
        elif choice == 1: 
            title = input(" Note title: ").strip()
            if not title:
                untitled_count = get_untitled_count(connection, page['id'])
                title = f"Untitled {untitled_count + 1}"
            content = input(" Note content: ").strip()
            if not content:
                print(" Note content cannot be empty. Please try again.")
                continue
            now = datetime.now().isoformat()
            save_note(connection, page_id, content, now, now, title)
            print(" Note saved.")
            notes = get_notes(connection, page['id'])  # Refresh notes after adding new one
            # Without it the new note won't show up in the list until you go back and re-enter the page menu even though it's in the database. This way the user can immediately see the new note in the list and interact with it.

        elif choice == 2:
            note_num = get_int_input(" Enter number to view: ")
            if 1 <= note_num <= len(notes):
                selected_note = notes[note_num - 1]
                print(f"\n  {selected_note['title']}:\n")
                print(f"  {selected_note['content']}")
            
            else:
                print(" Invalid number.")

        elif choice == 3:
            note_num = get_int_input(" Enter note number to edit: ")
            if 1 <= note_num <= len(notes):
                note = notes[note_num - 1]
                new_title = input(f" New title (press Enter to keep '{note['title']}'): ").strip()
                new_content = input(f" New content (press Enter to keep existing content): ").strip()
                title = new_title if new_title else note['title']
                content = new_content if new_content else note['content']
                now = datetime.now().isoformat()
                update_note(connection, note['id'], content, now, title)
                print(" Note updated.")
                notes = get_notes(connection, page_id)  # Refresh notes after update
            
            else:
                print(" Invalid number.")

        elif choice == 4:
            note_num = get_int_input(" Enter note number to delete: ")
            if 1 <= note_num <= len(notes):
                note = notes[note_num - 1]
                confirm = input(f" Are you sure you want to delete {note['title']}? Type 'yes' to confirm: ").strip().lower()
                if confirm == 'yes':
                    delete_note(connection, note['id'])
                    print(" Note deleted.")
                    notes = get_notes(connection, page_id)  # Refresh notes after deletion
                else:
                    print(" Deletion cancelled.")
            else:
                print(" Invalid number.")
            

def unknown_words_menu(connection, page):
    while True:
        print_separator()
        unknown_words = get_unknown_words_by_page(connection, page['id'])  # Fetch unknown words for the specific page

        if unknown_words:
            for i, entry in enumerate(unknown_words, start=1):
                print(f"   {i}. {entry['word']}")

        else:
            print(" No unknown words found in this page.")

        print("\n Options:\n")
        print("1. Mark a word as known")
        print("2. Add a note to a word")
        print("0. Go back")

        choice = input("\n What do you want to do? (1/2/0): ").strip()

        if choice == "0":
            break

        elif choice == "1":
            word_num = get_int_input("  Enter word number to mark as known: ")
            if 1 <= word_num <= len(unknown_words):
                entry_id = unknown_words[word_num - 1]['id']
                update_is_known(connection, entry_id, 1)
                print(f"  ✓ Word '{unknown_words[word_num - 1]['word']}' marked as known.")
            else:
                print("  Invalid number.")

        elif choice == "2":
            word_num = get_int_input("  Enter word number to annotate: ")
            if 1 <= word_num <= len(unknown_words):
                entry_id = unknown_words[word_num - 1]['id']
                note = input(f"  Note for '{unknown_words[word_num - 1]['word']}': ").strip()
                update_user_note(connection, entry_id, note)
                print(f"  ✓ Note saved for '{unknown_words[word_num - 1]['word']}': '{note}'")
            else:
                print("  Invalid number.")


def page_actions_menu(connection, book, page):
    while True:
        print_separator()
        book_title = book['title']
        page_number = page['page_number']
        print(f"{book_title} - Page {page_number}\n")
        print("What do you like to do?")
        print("1. Lookup a word")
        print("2. View/ add page notes")
        print("3. View unknown words on this page")
        print("0. Go back")

        choice = get_int_input("\nYour choice: ")

        if choice == 0:
            break
        
        elif choice == 1:
            word_lookup_menu(connection, page)

        elif choice == 2:
            page_notes_menu(connection, page)
          
        elif choice == 3:
            unknown_words_menu(connection, page)



def page_menu(connection, book):
    print_separator()
    book_id = book['id']
    book_title = book['title']
    pages = get_book_pages(connection, book_id)

    while True:
        print_separator()
        print(f"{book_title}\n")
        print(f"Pages:\n")

        for page in pages:
            if page['page_number'] == 0:
                continue  # skip page 0 if it exists
            
            print(f"   {page['page_number']}. Page {page['page_number']}")
        
        print("\n 0. Back to book list")

        choice = get_int_input("\n Pick a page number (or 0 to go back): ")

        if choice == 0:
            break
        
        selected_page = None
        for page in pages:
            if page['page_number'] == choice and page['page_number'] != 0:  # Ensure we don't select page 0
                selected_page = page
                break
        
        if selected_page:
            page_actions_menu(connection, book, selected_page)
            

        else:
            print(" Invalid page number. Try again.")


def book_menu(connection):
    books = get_all_books(connection)
    while True:
        print_separator()
        print(f"Your books:\n")

        for book in books:
            print(f"   {book['id']}. {book['title']}")

        print("\n    0. Back to notebook list")

        choice = get_int_input("\n Pick a book number (or 0 to go back): ")


        if choice == 0:
            break
        
        selected_book = None
        for book in books:
            if book['id'] == choice:
                selected_book = book
                break
            
        if selected_book:
            page_menu(connection, selected_book)

        else:
            print(" Book not found. Try again.")

def free_note_actions_menu(connection, notebook, note):
    while True:
        print_separator()
        print(f"Note: {note['title']}\n")
        print(f"Content:\n{note['content']}\n")
        print("Options:")
        print("1. Edit note")
        print("2. Delete note")
        print("0. Go back")

        choice = get_int_input("\nYour choice: ")

        if choice == 0:
            break

        elif choice == 1:
            new_title = input(f" New title (press Enter to keep '{note['title']}'): ").strip()
            new_content = input(f" New content (press Enter to keep existing content): ").strip()
            title = new_title if new_title else note['title']
            content = new_content if new_content else note['content']
            now = datetime.now().isoformat()
            update_free_note(connection, note['id'], content, now, title)
            print(" Note updated.")
            break 

        elif choice == 2:
            confirm = input(f" Are you sure you want to delete {note['title']}? Type 'yes' to confirm: ").strip().lower()
            if confirm == 'yes':
                delete_free_note(connection, note['id'])
                print(" Note deleted.")
                break  # Exit after deletion
            else:
                print(" Deletion cancelled.")

        else:
            print(" Unknown command. Try again.")


def free_note_menu(connection, notebook):
    print_separator()
    notebook_title = notebook['name']
    notebook_id = notebook['id']
    

    while True:
        notes = get_free_notes(connection, notebook_id)  
        print_separator()  
        print(f"{notebook_title} - Notes\n")
        print(f"Pages:\n")

        if notes:
            for i, note in enumerate(notes, start=1):
                print(f"   {i}. {note['title']} - (last updated at {note['updated_at']})")

        else:
            print(" No notes for this notebook yet.")

        print("\n Options:\n")
        print("a. Add new note")
        print("\n 0. Back to book list")

        choice = input("\n Pick a note number to view, 'a' to add, or 0 to go back: ").strip().lower()

        if choice == "0":
            break

        elif choice == "a":
                    title = input(" Note title (Enter to skip): ").strip()
                    content = input(" Note content: ").strip()
                    now = datetime.now().isoformat()
                    if not content:
                        print(" Note content cannot be empty. Please try again.")
                        continue

                    if not title:
                        untitled_count = get_untitled_free_note_count(connection, notebook['id'])
                        title = f"Untitled {untitled_count + 1}"

                    now = datetime.now().isoformat()
                    save_free_note(connection, notebook['id'], content, now, now, title)
                    print(" Note saved.")

        elif choice.isdigit() and 1 <= int(choice) <= len(notes):
            free_note_actions_menu(connection, notebook, notes[int(choice) - 1])

        else:
            print(" Invalid page number. Try again.")



def notebook_menu(connection):
    notebooks = get_notebooks(connection)
    while True:
        print_separator()
        print("  Your notebooks:\n")

        for notebook in notebooks:
            print(f"    {notebook['id']}. {notebook['name']}")

        print("\n    0. Back to main menu")

        choice = get_int_input("\n  Pick a notebook (or 0 to go back): ")

        if choice == 0:
            break
        
        selected_notebook = None
        for notebook in notebooks:
            if notebook['id'] == choice:
                selected_notebook = notebook
                break

        if selected_notebook:
            free_note_menu(connection, selected_notebook)

        else:
            print("  Notebook not found. Try again.")
    

            
            
def main_menu():
    connection = connect()

    while True:
        print_separator()
        print(" === LIBRARY CLI ===\n")
        print(" 1. Browse books")
        print(" 2. View notebooks")
        print(" 0. Quit")

        choice = get_int_input("\n Your choice: ")

        if choice == 0:
            print(" Goodbye!")
            break
        
        elif choice == 1:
            book_menu(connection)

        elif choice == 2:
            notebook_menu(connection)

        else:
            print("  Unknown option. Try again.")


if __name__ == "__main__":
    main_menu()


