# Worship Flow Scripts

- yaag_scraper.py takes a year and then pulls in all verse references for each date
  - need to add which service each date is for
- bible_to_freeshow.py - still need to get it to intake the yaag_text file correctly but currently can generate basic freeshow slides and text files for typed in references
  - Need to figure out the stray comma in the show titles
- table_to_outline.py generates a pretty typst worship outline from a tsv table of all the data
- for worshipPlanning.typ strip out all the functions that are not needed for generating the outline and maybe even clean up the ones that are there so they are simpler. Also maybe make a special readings lib so that readings can get generated easier by the bible_to_typst.py prototype
-
