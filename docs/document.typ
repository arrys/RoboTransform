// https://typst.app/docs/reference/symbols/sym/
#import "@preview/elsearticle:1.0.0": *
#import "@preview/codly:1.3.0": *
#import "@preview/codly-languages:0.1.1": *
#show: codly-init.with()

#let abstract = [
Model to model tranformations from RoboChart to RoboSAPIENS AADL.
]

#show: elsearticle.with(
  title: "Model Tranformations",
  authors: (
    (
      name: "Arkadiusz Ryś",
      affiliation: "University of Antwerp",
      corr: "arkadiusz.rys@uantwerpen.be",
    ),
  ),
  journal: "Draft",
  abstract: abstract,
  keywords: ("workflow", "modelling"),
  format: "review",
  //line-numbering: true,
)

#let textx = [textX]
#let xtext = [Xtext]

#let references = [```xtext
operation=[OperationSig|QualifiedName]
```]
#let body = [```textx
Function:
  'function' name=ID '(' (parameters+=Parameter[','])? ')' ':' kind=Type
  '{' body=FunctionBody
    //( 'precondition' preconditions+=Expression | 'postcondition' postconditions+=Expression)*
  '}'
;
FunctionBody: elements*=FunctionBodyContent;
FunctionBodyContent: /[^{}]+/ | NestedBlock;
NestedBlock: '{' body=FunctionBody '}';
```]
#let terminals = [```xtext
terminal FLOAT returns ecore::EFloat: ('0'..'9')+'.'('0'..'9')+;
```]
#let subclassing = [```xtext
VectorType returns Type:
	{VectorType} 'vector' '(' base=Type ',' size=Atomic ')' |
	{MatrixType} 'matrix' '(' base=Type ',' rows=Atomic ',' columns=Atomic ')' |
	TypeRef
;
```]

= Introduction

== Grammar differences

The grammar has key differences from the original RoboSAPIENS #xtext grammar.
#figure(
table(
  columns: (auto, auto, auto),
  inset: 4pt,
  align: top,
  table.header(
    [], [*#xtext*], [*#textx*],
  ),
  [*References*], [References to existing concepts during parsing], [Parses strings as references],
  [*Body*], [Captures sub-elements], [Captures body as one element],
  [*Terminals*], [Uses 'real' and other defined terminals], [Uses built-in #textx terminals with additions where none match],
  [*Sub-classing*], [Uses subclasses of rules], [Rules are rewritten to avoid subclassing],
),
  caption: [Difference between the original #xtext and the #textx parsing],
) <differences>
Notably it differs on the points in Table@differences.
Using references like specified in the #xtext grammar is simply not possible.
We therefore, converted all references to match the names of the defined object.
The reason for not being able to use the refences is the way the files are split up.
The object definitions are not always present in the file being parsed.
It is therefore not possible to know whether an object of such a type or name has already been defined.
We fall back to simply parsing the name or type of the object as a string and the validation can be performed when all files are parsed.
#references

We also skip parsing some of the bodies of elements like functions.
We do this to simplify the conversion of the grammar as we do not use the concepts defined in these blocks.
This limitation can be removed if the concepts end up being needed.
#body

As the grammar is based on #textx, we use the built-in terminals where possible.
#terminals

Lastly we replaced all the rules which make use of subclassing, simply because #textx does not support these.
#subclassing

== Transformation
The current transformation does not support Matrices and Sequences. This is because AADL doesn't properly support unbounded arrays.
We also don't parse nested elements like state machine states.
The event to port mapping is missing.
The transition and connection parts might not be correct.
We don't convert all Variables and Types to data because this would add a lot of extra.

#bibliography("references.bib")
