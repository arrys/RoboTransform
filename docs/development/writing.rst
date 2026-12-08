Writing documentation
=====================

Use simple words and a steady rhythm. Start with the result or task, then give the
details needed to use it. Keep one main idea in each paragraph. Mix short sentences with
longer explanations where the subject needs them.

Structure
---------

- Put task instructions in ``guides/``.
- Put definitions, mappings, and API details in ``reference/``.
- Put contributor instructions and project status in ``development/``.

Link to the page that explains the topic.
Describe how the project works today.

Formatting
----------

Use reStructuredText for authored pages, UTF-8 encoding, LF line endings, and a final
newline. Use sentence case for headings, preserving names such as RoboChart, AADL, and
rpclpy.

Underline page titles with ``=``, section headings with ``-``, and subsections with
``~``. Keep one blank line between blocks. Wrap prose near 88 columns when practical;
commands, paths, and URLs may be longer.

Use ``code-block`` directives with ``console``, ``python``, or ``text``. Use literal
markup for identifiers, ``list-table`` for comparisons, ``doc`` roles for page links,
and ``download`` roles for local evidence files. The settings in ``docs/.editorconfig``
cover indentation and line endings.

Tone
----

Write for a reader who is 12. Explain new terms when they first appear.
Use full stops and commas. Leave out em dashes and comparisons that do not
help the reader understand the task.

Build with warnings treated as errors before publishing. The command is in
:doc:`/development/setup`.
