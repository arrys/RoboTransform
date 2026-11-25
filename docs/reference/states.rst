State machines
==============

RoboChart state machines are parsed as ``StateMachineDef`` objects. Top-level
state-machine elements are stored on the state machine itself. Nested state content is
stored inside the parent ``State`` object.

For example:

.. code-block:: text

   stm Controller {
     event done
     initial i0

     state Parent {
       entry done

       initial inner0
       state ChildA {}
       state ChildB {}

       transition innerInit {
         from inner0
         to ChildA
       }

       transition childStep {
         from ChildA
         to ChildB
         action done
       }
     }

     state Outside {}

     transition enterParent {
       from i0
       to Parent
     }
   }

The parser builds this tree:

.. code-block:: text

   StateMachineDef
   ├─ nodes
   │  ├─ Initial(i0)
   │  ├─ State(Parent)
   │  │  ├─ actions: [EntryAction]
   │  │  ├─ nodes
   │  │  │  ├─ Initial(inner0)
   │  │  │  ├─ State(ChildA)
   │  │  │  └─ State(ChildB)
   │  │  └─ transitions
   │  │     ├─ innerInit: inner0 -> ChildA
   │  │     └─ childStep: ChildA -> ChildB
   │  └─ State(Outside)
   └─ transitions
      └─ enterParent: i0 -> Parent

The grammar rule responsible is ``State`` in
``src/robotransform/robochart/robochart.tx``. A state body can contain:

- ``nodes+=Node``
- ``transitions+=Transition``
- ``actions+=Action``

This means nested states are not separate ``StateMachineDef`` objects. They are ordinary
``State`` nodes contained by another ``State``.

AADL lowering
-------------

During conversion, nested states are flattened into Behavior Annex state names using
scoped names. For example:

.. code-block:: text

   Parent
   Parent__ChildA
   Parent__ChildB

Nested transitions are resolved in their local state scope and emitted as Behavior Annex
transitions between the flattened state names.
