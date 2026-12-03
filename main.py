import os
import pdfplumber
import spacy
import csv
import re
from database import (connect, create_tables, save_notebook,
                      save_book, save_page, save_vocab_entries,
                      save_chunk_lookups, update_overall_cefr,
                      get_book_vocab, get_notebooks, get_book_pages, get_book_by_path, delete_book, delete_notebook)
from datetime import date

SPACY_TO_FLELEX ={
        "NOUN" : "NOM",
        "PROPN" : "NOM",
        "VERB" : "VER",
        "ADJ" : "ADJ",
        "ADV" : "ADV"
    }

def load_cefr_list(filepath): # This function loads the CEFR levels from a TSV file and returns a dictionary mapping words (and their corresponding POS tags) to their CEFR levels.
    cefr_dict ={}
    with open(filepath, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter = "\t")

        for row in reader:
            word = row['word'].strip().lower()
            tag = row['tag'].strip()
            level = row['level'].strip()

            precise_key = (word, tag)
            cefr_dict[precise_key]= level

            if word not in cefr_dict: # store plain word key only once (first entry wins)
                cefr_dict[word] = level
        
    return cefr_dict 

def get_cefr_level(lemma, spacy_pos, cefr_dict): # This function retrieves the CEFR level for a given lemma and its corresponding spaCy POS tag from the cefr_dict. It first checks for a precise match using both the lemma and the mapped FLELEX tag. If no precise match is found, it falls back to checking for a match using just the lemma. If neither is found, it returns None, indicating that the CEFR level is unknown.
    lemma = lemma.strip().lower()
     
    flelex_tag= SPACY_TO_FLELEX.get(spacy_pos)

    if flelex_tag:
       precise_key = (lemma, flelex_tag)
       if precise_key in cefr_dict:
           return cefr_dict[precise_key]
    
    if lemma in cefr_dict: # Fallback to plain lemma lookup if no precise match is found
        return cefr_dict[lemma]
    
    return None

nlp = spacy.load("fr_core_news_md")

cefr_dict = load_cefr_list("FleLex_TT_Beacco.tsv") # Load the CEFR levels from the TSV file into a dictionary for later use in determining the CEFR level of words based on their lemma and POS tag.

def main():
    pdf_path = "Oscar_dame_rose.pdf"  # Replace with your PDF file path

    connection = connect() # Establish a connection to the database
    create_tables(connection)
    import_book(connection, pdf_path, "Oscar et la dame rose")
    connection.close()


def import_book(connection,pdf_path, title):
    pdf_path = os.path.abspath(pdf_path)  # Ensure the PDF path is absolute to avoid issues with relative paths
    if get_book_by_path(connection, pdf_path):
        print(f" '{title}' is already imported.")
        return None  # If the book is already imported, exit the function early to avoid duplicate entries in the database.

    book_id = None  # Initialize book_id to None in case of an error during the import process
    new_notebook_id = None  # Initialize new_notebook_id to None in case of an error during the import process
    try:
        with pdfplumber.open(pdf_path) as pdf:
            new_notebook_id = save_notebook(connection, title, date.today().isoformat())
            book_id = save_book(connection, new_notebook_id, title, pdf_path, date.today().isoformat())
            save_page(connection, book_id, 0)
            total = len(pdf.pages)
            for page_num, page in enumerate(pdf.pages, start=1):
                print(f" Processing page {page_num}/{total}...")
                text = page.extract_text()
                if not text: # If the page has no text, skip it to avoid creating empty notes and lookups. For image only or empty pages.
                    continue
                vocab_entries, chunk_lookup = analyze_text(text)
                page_id = save_page(connection, book_id, page_num)
                save_vocab_entries(connection, page_id, vocab_entries)
                save_chunk_lookups(connection, page_id, chunk_lookup)

        book_vocab = get_book_vocab(connection, book_id) # Retrieve all vocab entries for the book from the database to calculate the overall CEFR level based on the collected vocabulary.
        overall_cefr = calculate_overall_cefr(book_vocab)
        update_overall_cefr(connection, book_id, overall_cefr)
        return book_id 

    except Exception as e:
        print(f" Import failed: {e}")
        if book_id is not None:
            delete_book(connection, book_id)  # If an error occurred during the import process, delete the partially imported book to maintain database integrity.
        if new_notebook_id is not None:
            delete_notebook(connection, new_notebook_id)  # If an error occurred during the import process, delete the partially created notebook to maintain database integrity.
        return None  # Return None to indicate that the import was unsuccessful due to an error.
    

def extract_text_from_pdf(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        text = ""
        for page in pdf.pages:
            text += page.extract_text() + "\n"  # Add a newline after each page's text
    return text

def extract_text_from_pdf_page(pdf_path, page_number):
    with pdfplumber.open(pdf_path) as pdf:
        if 1 <= page_number <= len(pdf.pages):
            page = pdf.pages[page_number - 1]
            return page.extract_text()
        else:
            raise ValueError(f"Page number {page_number} is out of range. The document has {len(pdf.pages)} pages.")
    
    

# This function can be called with extract_text_from_pdf_page(pdf_path, page_number) to anlayze a specific page's text or with extract_text_from_pdf(pdf_path) to analyze the entire document's text. 
# *Seperation of concerns* — this function is only responsible for analyzing the text and returning a list of unique vocab entries, while the other functions are responsible for extracting text and printing results. This makes the code more modular and easier to maintain.
def analyze_text(text): 
    keep_pos = {"NOUN", "VERB", "ADJ", "ADV", "PROPN"} # Only keep nouns, verbs, adjectives, adverbs, and proper nouns for vocabulary learning. Other parts of speech are less relevant for this purpose.
    skip_deps = {"obj", "iobj", "obl:arg"} # Skip COI/COD pronouns, which are often not useful for vocabulary learning and can clutter the results. obl:arg is a dependency label for oblique arguments, which can also be skipped for this purpose.
    text = re.sub(r"-\n\s*", "", text)  # Remove hyphenated line breaks to avoid splitting words across lines
    text = text.replace('\n', ' ')
    doc = nlp(text) # Creates a more clever doc object that can be analyzed with spaCy's features
    vocab_entries = [] 
    for token in doc: # The words like bien-aimé divided into bien, - and aimé during tokenization and saved as separate individual tokens. But for now it's fine since the both bien and aimé are meaningful words on their own. We can later add a feature to detect hyphenated words and combine them into a single entry if needed.
        if not token.is_alpha or token.pos_ not in keep_pos: # Skip punctuation, spaces, determiners, conjunctions
            continue
        
        if token.dep_ in skip_deps and token.pos_ == "PRON": # Skip COI/COD pronouns
            continue
        
        entry = { # Create a dictionary for each token with relevant information for vocabulary learning
            "word": token.text.lower(),
            "lemma": token.lemma_.lower(), # The lemma is the base form of the word, which is useful for vocabulary learning as it allows users to learn the root form of a word rather than its inflected forms.
            "pos": token.pos_,
            "gender": token.morph.get("Gender", [None])[0],
            "number": token.morph.get("Number", [None])[0],
            "tense": token.morph.get("Tense", [None])[0],
            "cefr": get_cefr_level(token.lemma_.lower(), token.pos_, cefr_dict)
        }
        vocab_entries.append(entry)

    seen = set()
    unique_entries = [] # Filter out duplicate entries based on the word, keeping only the first occurrence of each unique word. This ensures that the vocabulary list is concise and does not contain redundant entries.
    for entry in vocab_entries:
        if entry["word"] not in seen:
            seen.add(entry["word"])
            unique_entries.append(entry)

    # unique_entries is a list of dictionaries, each representing a unique vocabulary entry with its associated information (word, lemma, POS, gender, number, tense, and CEFR level). This list can be used for further processing, such as saving to a database or displaying to the user.

#=======================================================================================================================
# After this line, the code is focused on extracting noun chunks for auto-suggestion. analyze_text() might be a bit broad with these two separate concerns. I will lean on that later. 
    chunk_lookup = {}

    for chunk in doc.noun_chunks:

        if chunk.root.pos_ == "PRON": # To get rid of subject pronouns like je
            continue

        # This part is for filtering out chunk suggestions. 
        # Separate article tokens from content tokens
        article_tokens = [t for t in chunk if t.pos_ == 'DET'] # Get the article tokens (determiners) from the chunk
        skip_pos_in_chunks = {"DET", "PRON", "CCONJ", "SCONJ", "ADV", "PUNCT", "PART", "AUX"}
        content_tokens = [t for t in chunk # Get the content tokens (meaningful words) from the chunk, filtering out certain parts of speech and non-alphabetic tokens
                  if t.pos_ not in skip_pos_in_chunks
                  and re.search(r"[a-zA-ZÀ-ž]", t.text)] # the token contains at least one actual letter. This catches noise tokens that slipped through POS filtering — stray punctuation, numbers, symbols that spaCy might have assigned a content POS tag to incorrectly.
        
        if not content_tokens:  # ← skip if nothing meaningful remains after filtering
            continue

        # Reconstruct article prefix as a string
        article_prefix = " ".join(t.text.lower() for t in article_tokens)

        # Reconstruct content words as a list
        content_words = [t.text.lower() for t in content_tokens] # extracts and lowercases the text from each content token, but keeps them as a list rather than joining them

#=======================================================================================================================
# Might be tricky in some cases to get the right article for a chunk. For example, "le chat" and "la chatte" are both valid chunks, but they have different articles. The current implementation will just take the first article it finds in the chunk, which might not always be correct. A more sophisticated approach would be to analyze the gender and number of the content words and choose the appropriate article based on that. But for now, this simple approach should work for most cases.

        # For each content word, generate its suffix and full chunk with article
        for i, word in enumerate(content_words):
            suffix = " ".join(content_words[i:])
            full_with_article = (article_prefix + " " + suffix).strip()

            suggestions = []
            if suffix != full_with_article: # Avoid duplicates when no article exist
                suggestions.append(suffix)
            suggestions.append(full_with_article)

             # Append to existing suggestions or create new entry
             # This part is for building a dictionary where each unique content word maps to a list of suggested phrases (suffixes and full chunks with articles) that can be used for vocabulary learning. It ensures that each word has a comprehensive set of suggestions without duplicates.
            if word in chunk_lookup:          # key already exists from a previous chunk
                for s in suggestions:
                    if s not in chunk_lookup[word]:   # avoid storing duplicates
                        chunk_lookup[word].append(s)  # add to existing list
            else:
                chunk_lookup[word] = suggestions      # first time seeing this word, create fresh

    # chunk_lookup is a dictionary where each key is a unique content word from the noun chunks, and the value is a list of suggested phrases (suffixes and full chunks with articles) that can be used for vocabulary learning. This allows for more contextually rich suggestions when learning new words.

    return unique_entries, chunk_lookup


def calculate_overall_cefr(vocab_entries, percentile=75):
    if not 0 <= percentile <= 100:
        raise ValueError("percentile must be between 0 and 100")
    
    CEFR_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]
    rateable_pos = {"NOUN", "VERB", "ADJ", "ADV", "PROPN"}
    assumed_level = "B2" # Default level for unknown words
    levels = []
    for entry in vocab_entries:
        if entry['cefr'] in CEFR_ORDER:
            levels.append(entry['cefr']) # Only consider entries with known CEFR levels and valid POS for overall level calculation
        elif entry['cefr'] is None and entry['pos'] in rateable_pos:
            levels.append(assumed_level) # If the word is a rateable POS but has no known CEFR level, assume it's B2 for overall level calculation

    if not levels:
        return None # If there are no rateable words with known or assumed levels, we can't determine an overall level
    
    numeric = sorted([CEFR_ORDER.index(level) for level in levels])
    index = int(len(numeric) * (percentile / 100))
    index = min(index, len(numeric) - 1) # Ensure the index does not exceed the bounds of the list
    return CEFR_ORDER[numeric[index]] # Return the CEFR level corresponding to the calculated index, which represents the specified percentile of the sorted list of CEFR levels for the rateable words in the vocabulary entries. This provides an overall CEFR level that reflects the user's vocabulary proficiency based on the analyzed text.
        


def extract_clean_words_by_page(pdf_path):
     with pdfplumber.open(pdf_path) as pdf:
        all_pages = {}
        pattern = r"^[a-zA-Z0-9'\-\u00C0-\u017E]+$" # Pattern to match words (alphanumeric, apostrophes, and hyphens)

        for page_num, page in enumerate(pdf.pages, start=1):
            page_dict = page.extract_words() # Extract words as a list of dictionaries

            filtered = []
        
            for word in page_dict: # word is still a dict here, not just the text
                if is_page_number(word, page_dict, page.height): # If the word is a page number, skip it
                    continue # Skip page numbers entirely
                
                text = word['text'] # Get the text of the word
                
                if re.match(pattern, text):
                    filtered.append(text.lower()) # If the word matches the pattern, add it to the filtered list in lowercase
                else:
                    cleaned = re.sub(r"[^a-zA-Z0-9'\-\u00C0-\u017E]", "", text).strip() # Remove non-alphanumeric characters from the word
                    if cleaned and re.search(r"[a-zA-ZÀ-ž]", cleaned): # If the resulting word is not empty, add it to the filtered list
                        filtered.append(cleaned.lower())
                all_pages[page_num] = list(dict.fromkeys(filtered)) # Remove duplicates while preserving order

        return all_pages # Return the list of filtered words
     
def get_page_words(pdf_path, page_number):
    all_pages = extract_clean_words_by_page(pdf_path)
    return all_pages.get(page_number, []) # Return the list of filtered words for the specified page number, or an empty list if the page number is not found


def is_page_number(word, page_dict, page_height):
    top_boundary, bottom_boundary = get_margin_boundaries(page_dict, page_height)
    
    in_top_margin = word['top'] < top_boundary
    in_bottom_margin = word['top'] > bottom_boundary
    
    if not (in_top_margin or in_bottom_margin):
        return False
    
    return bool(re.search(r"\d", word['text']) and not re.search(r"[a-zA-ZÀ-ž]", word['text']))


def get_margin_boundaries(page_dict, page_height):
    if not page_dict:
        return page_height * 0.1, page_height * 0.9  # fallback defaults
    
    tops = [word['top'] for word in page_dict]
    tops.sort()
    
    # Ignore the top and bottom 10% of word positions
    trim = max(1, len(tops) // 10)  # Ensure at least one word is trimmed from each end
    main_block_start = tops[trim]
    main_block_end = tops[-trim]
    
    return main_block_start, main_block_end
      

  
def print_dict(pages_dict): # This function prints the words for each page in a readable format
    for page_num, words in pages_dict.items():
        print(f"\n--- Page {page_num} ---")
        for word in words:
            print(word)


def print_list(list_of_words):
    for word in list_of_words:
        print(word)


if __name__ == "__main__":
    main()