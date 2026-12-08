Types
=====

This RoboChart model gives a sensor a record with a sequence, a pair of
values, a vector, and a matrix.

.. code-block:: text

   package CollectionExample

   record ScanWindow {
     readings : Seq(real)
     bounds : real * real
     direction : vector(real, 3)
     transform : matrix(real, 3, 3)
   }

   stm Sensor {
     var window : ScanWindow
     initial start
     state Ready {}
     transition initialize {
       from start
       to Ready
     }
   }

Types in AADL
-------------

The converter maps common RoboChart types to AADL.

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

A collection holds several values. A product groups values that can have
different types. RoboTransform stores those details in a ``TypeReference``.
The table shows the field types written to AADL.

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

The saved model keeps dimensions when the type has them. For example,
the matrix in this model keeps both dimensions, ``[3, 3]``.

Types in Python
---------------

Records become Python dataclasses, which give a name and a type to each field.

The Python generator reads the type details from ``TypeReference``.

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

The generator uses the saved collection details to choose the right Python type.
