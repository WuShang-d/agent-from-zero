---
name: pdf
description: Work with PDF files - inspect layout, extract text and tables, fill forms, and generate new documents.
---

# PDF

## Decide what the task needs

- **Read** - extract text, tables, or metadata.
- **Inspect** - check layout, page count, fonts, or rendered output.
- **Write** - generate a new PDF, fill a form, or merge and split pages.

## Reading

- Extract with a text layer first. If the output is empty or garbled, the page
  is likely a scan and needs OCR or a rendered-image pass.
- For tables, extract with the layout preserved. A plain text dump loses
  column alignment and turns tables into unusable noise.
- Check page count and page size before parsing: the page model is what most
  extraction bugs come from.

## Writing

- Build the page from a layout you can inspect, then render and look at it.
- Numbers in a generated table must come from the source data, never be
  retyped by hand.
- Keep enough margin for the printer; content clipped at the page edge is
  usually a margin bug, not a font bug.

## Verify

Render the pages and read them. A PDF that opens is not a PDF that is correct.
Check that text is selectable, that no page is blank, and that the last page is
not an accidental duplicate of the one before it.
