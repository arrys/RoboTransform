Types
=====


RoboChart types appear in two places in the parsed model:

- type declarations stored on ``Package.types``
- type expressions attached to fields, events, parameters, variables, functions,
  casts, and typed quantifier variables

For example:

.. code-block:: text

   package TypeShapes
   
   type Label
   
   record Pose {
     x : real
     y : real
     valid : boolean
   }
   
   record ScanWindow {
     readings : Seq(real)
     bounds : real * real
     direction : vector(real, 3)
     transform : matrix(real, 3, 3)
   }
   
   enumeration Mode {
     Idle
     Moving(real)
   }
   
   interface Sensors {
     event pose : Pose
     event scans : Seq(real)
   }
   
   function choose(window : ScanWindow) : Mode {
     precondition window.valid
   }


The parsed declaration shape is:

.. code-block:: text

   Package TypeShapes
   
   types:
     PrimitiveType Label
   
     RecordType Pose
       fields:
         x: Type(real)
         y: Type(real)
         valid: Type(boolean)
   
     RecordType ScanWindow
       fields:
         readings: Type(Seq(real))
         bounds: Type(real * real)
         direction: Type(vector(real, 3))
         transform: Type(matrix(real, 3, 3))
   
     Enumeration Mode
       literals:
         Idle
         Moving(Type(real))
   
   interfaces:
     Sensors
       event pose: Type(Pose)
       event scans: Type(Seq(real))
   
   functions:
     choose(window: Type(ScanWindow)): Type(Mode)


Type Expression Shape
---------------------


Every type expression starts with ``Type``. The nested objects describe the
operator shape:

.. code-block:: text

   Type
     source: FunctionType
       source: ProductType
         types:
           VectorType
             source: TypeRef | VectorDef | MatrixDef
       target: FunctionType?
     target: Type?


The grammar rules are:

.. code-block:: text

   Type: source=FunctionType ('<->' target=Type)?;
   
   FunctionType:
     source=ProductType ('->' target=FunctionType)?
   ;
   
   ProductType:
     types=VectorType ('*' types=TypeRef)*
   ;
   
   VectorType:
     source=VectorDef | source=MatrixDef | source=TypeRef
   ;
   
   VectorDef: 'vector' '(' base=Type ',' size=Atomic ')';
   MatrixDef: 'matrix' '(' base=Type ',' rows=Atomic ',' columns=Atomic ')';
   
   TypeRef:
     type=SetType
     | type=SeqType
     | type=AnyType
     | '(' type=Type ')'
     | type=QualifiedName
   ;
   
   SetType: 'Set(' domain=Type ')';
   SeqType: 'Seq(' domain=Type ')';
   AnyType: '?' identifier=ID;


This means simple names and primitive names are also parsed as ``QualifiedName``
inside a ``TypeRef``.

Supported Forms
---------------


The parser accepts these declaration forms:

.. list-table::
   :header-rows: 1

   * - RoboChart form
     - Parsed as
     - Notes
   * - ``type Label``
     - ``PrimitiveType``
     - Declares a named type alias or primitive-like type.
   * - ``record Pose { ... }``
     - ``RecordType``
     - Same parsed concept as ``datatype``.
   * - ``datatype Pose { ... }``
     - ``RecordType``
     - Alias syntax for records.
   * - ``enumeration Mode { Idle Moving(real) }``
     - ``Enumeration``
     - Literals may carry typed payloads.


The parser accepts these expression forms:

.. list-table::
   :header-rows: 1

   * - RoboChart form
     - Parsed as
     - Example
   * - ``real``, ``boolean``, ``int``, ``nat``, ``Pose``
     - ``TypeRef(QualifiedName)``
     - ``event pose : Pose``
   * - ``Seq(T)``
     - ``SeqType``
     - ``Seq(real)``
   * - ``Set(T)``
     - ``SetType``
     - ``Set(int)``
   * - ``A * B``
     - ``ProductType``
     - ``real * real``
   * - ``vector(T, n)``
     - ``VectorDef`` inside ``VectorType``
     - ``vector(real, 3)``
   * - ``matrix(T, r, c)``
     - ``MatrixDef`` inside ``VectorType``
     - ``matrix(real, 3, 3)``
   * - ``A -> B``
     - ``FunctionType``
     - ``real -> boolean``
   * - ``A <-> B``
     - ``Type`` with ``target``
     - bidirectional relation type
   * - ``?T``
     - ``AnyType``
     - wildcard-style type variable
   * - ``(T)``
     - nested ``Type`` inside ``TypeRef``
     - ``(real * real)``


Processor Metadata
------------------


After parsing, processors add convenience metadata:

- ``FunctionType.source_chain`` and ``FunctionType.final_target`` flatten chained
  function types such as ``A -> B -> C``.
- ``ProductType.flat_types`` stores the product elements from ``A * B * C``.
- ``VectorType.flattened`` stores the base type for vector, matrix, or plain
  reference sources.

The original parsed tree is still retained.

AADL Lowering
-------------


The converter lowers RoboChart types conservatively.

.. list-table::
   :header-rows: 1

   * - RoboChart source
     - AADL model
   * - ``boolean``
     - ``Base_Types::Boolean``
   * - ``int``
     - ``Base_Types::Integer``
   * - ``nat``
     - ``Base_Types::Natural``
   * - ``real``
     - ``Base_Types::Float``
   * - local record field type
     - local AADL ``data`` component type
   * - other named type
     - ``messages::<type>``
   * - record/datatype declaration
     - AADL ``data`` component type
   * - record field
     - ``provides data access <type>``
   * - typed event
     - ``event data port <type>``


Collection and product-like types keep metadata in the intermediate AADL model
through ``TypeReference``, but the emitted AADL field type is approximated:

.. list-table::
   :header-rows: 1

   * - RoboChart source
     - ``TypeReference.collection_kind``
     - Emitted AADL field type
   * - ``Seq(T)``
     - ``sequence``
     - element type ``T``
   * - ``A * B``
     - ``product``
     - first element type ``A``
   * - ``vector(T, n)``
     - ``vector``
     - element type ``T``
   * - ``matrix(T, r, c)``
     - ``matrix``
     - element type ``T``


The dimensions and source spelling are preserved in the intermediate model when
available, for example ``dimensions=[3]`` for ``vector(real, 3)`` and
``dimensions=[3, 3]`` for ``matrix(real, 3, 3)``.

Primitive declarations and enumerations are parsed, but they are not currently
lowered as dedicated AADL data or enumeration types. Function, relation, set,
and wildcard type expressions are parsed, but AADL generation only uses the
parts needed by current fields, ports, variables, and operation signatures.

Python Lowering
---------------


Generated Python is produced from the AADL model, not directly from the
RoboChart type tree.

AADL ``data`` component types become Python dataclasses:

.. code-block:: python

   @dataclass
   class Pose:
       x: float
       y: float
       valid: bool


The Python type mapper handles the structured ``TypeReference`` metadata:

.. list-table::
   :header-rows: 1

   * - AADL model type
     - Python annotation
   * - ``Base_Types::Boolean``
     - ``bool``
   * - ``Base_Types::Float``
     - ``float``
   * - ``Base_Types::Integer``
     - ``int``
   * - ``Base_Types::Natural``
     - ``int``
   * - ``Base_Types::String``
     - ``str``
   * - ``sequence``
     - ``list[T]``
   * - ``product``
     - ``tuple[A, B, ...]``
   * - ``vector``
     - ``list[T]``
   * - ``matrix``
     - ``list[list[T]]``
   * - named local type
     - local Python class name


Because Python is generated after AADL lowering, any RoboChart type information
that is only preserved as AADL comments or approximated AADL field types is not
fully executable in Python.
