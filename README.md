# Reading Assistant

A command-line reading companion for French. Point it at a PDF and it
extracts every word, grades it by CEFR level, and keeps track of what
you already know across books and reading sessions.

Built for my own French reading, which is also why the vocabulary model
is shaped the way it is.

## What it does

- **Extracts text page by page** from a PDF with `pdfplumber`, so a
  word's position in the book is preserved.
- **Lemmatizes and tags** every token with spaCy's French model, so
  inflected forms collapse to the dictionary form before lookup.
- **Grades each word A1-C2** against FLELex, a French lexicon with
  frequency-derived CEFR levels, and estimates an overall level for the
  whole book.
- **Looks words up in context.** For any word on a page it shows the
  surface form, its base form when they differ, part of speech,
  grammatical gender, and CEFR level.
- **Tracks what you know.** Words are marked known or unknown and that
  state persists, so each page can list only what is still unfamiliar.
- **Takes notes** on individual words, on pages, and on notebooks —
  with titles, timestamps, and editing.

Everything is stored in a single SQLite file.

## Status

The pipeline runs end to end: PDF in, graded and stored vocabulary out,
browsable and annotatable through the CLI.

Known limitations:

- **Ingestion is not in the CLI.** Adding a book or creating a notebook
  happens in `main.py`, where the PDF path is hardcoded.
- **The notebook-to-book hierarchy exists in the database but not in
  the interface.** The CLI lists all books flatly; notebooks currently
  lead only to their free notes.
- **Chunk suggestions are stored but not surfaced.** Multi-word lookups
  are recorded during ingestion and queryable, but no menu exposes them
  yet.
- **Word lookup is page-scoped.** There is no book-wide or
  library-wide search for a word.
- French only. The tag mapping and the lexicon are both
  French-specific; another language needs its own graded word list.
- Words FLELex does not cover return no level rather than an estimate.

## Planned

- **English definitions, dictionary first.** spaCy and FLELex give the lemma,
  the part of speech and how hard a word is, but not what it means. The plan
  is a cascade resolved at lookup time: check an offline dictionary first, and
  fall back to an LLM only where the dictionary is weak - slang, literary and
  archaic usage, choosing which sense of a polysemous word is the one in this
  sentence, and glossing multi-word chunks, which a word-by-word lookup
  mangles. Resolving on lookup rather than during ingestion keeps the number
  of calls down to the handful of words a reader actually stops on, and the
  split makes coverage measurable: how much the dictionary carried, how much
  needed the model.

## Setup

Requires Python 3.11+.

    pip install -r requirements.txt
    python -m spacy download fr_core_news_md

Two files are not in this repository and have to be supplied:

1. **A PDF to read.** Any French text. Set its path in `main.py`.
2. **The FLELex lexicon** (`FleLex_TT_Beacco.tsv`), a graded French
   word list produced by CENTAL at UCLouvain. It is distributed under
   its own license, so it is not redistributed here — download it from
   the project's own page and place the TSV in the project root.

Then:

    python main.py     # ingest the PDF into the database
    python cli.py      # browse, annotate, mark words known

## Design decisions

- **A translation layer between two tagsets.** spaCy emits universal
  POS tags; FLELex uses its own. A small mapping table converts one to
  the other so lookups line up instead of silently missing.
- **Two-tier lookup.** A word is looked up first as a (lemma, tag)
  pair, and only falls back to the bare lemma if that misses. French
  has many forms that are a noun in one reading and a verb in another,
  and grading them by the wrong reading would put words at the wrong
  level.
- **First entry wins for the fallback key.** When the same lemma
  appears under several tags, the bare-lemma entry keeps the first
  level seen rather than being overwritten repeatedly.
- **Gender is stored alongside the level.** For a French learner,
  knowing a noun's gender matters as much as knowing how hard it is.
- **Page-level storage.** Vocabulary rows reference the page they came
  from, so the database can answer "what is still unknown on this
  page" rather than only "what is in this book".
- **Known/unknown is user state, not corpus state.** The lexicon says
  how hard a word is in general; the database says whether this reader
  knows it.
- **SQLite, one file, no server.** The whole reading history is a
  single file that can be copied or backed up.
- **No corpus data in the repository.** The lexicon and the books are
  licensed material; the code documents where to get them instead of
  shipping them.

## Notes

I wrote the first version of each piece myself and used an LLM as a
reviewer, then worked through its corrections. The data model and the
linguistic decisions above are mine.
