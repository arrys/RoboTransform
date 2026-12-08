State machines
==============

A state machine describes what a part can do and when it changes state.
RoboTransform reads a RoboChart state machine into ``StateMachineDef`` objects. A state can hold smaller states. RoboTransform stores them inside the parent ``State`` object.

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


State names in AADL
-------------------

AADL uses one list of states in the Behavior Annex. RoboTransform joins the
parent and child names with two underscores.

.. code-block:: text

   Parent
   Parent__ChildA
   Parent__ChildB

RoboTransform looks up the start and end of each transition inside its parent
state. The AADL transition uses the joined names.

Navigation verification
-----------------------

For the navigation example's ``Adaptation_Legitimate`` machine, the textual AADL
export splits the two receives into dispatch steps. The thread waits for
``verifyPlan``, ``lidarMasks``, and ``directions`` at separate complete states.
It executes the rotation loop and sends ``planAccepted`` or ``planRejected``
before returning to ``WaitForSignal``.

The annex lists what goes into and comes out of each helper function. These
functions choose the first mask, count commands, combine rotated masks, and
check the result. RoboTransform writes the Python functions and calls them
when signals arrive. The AADL names the lidar history sequence types. The JSON
file keeps the RoboChart actions and type details.

The Monitor, Analyse, and Plan annexes also show when signals arrive and
when results go out. Their helpers process scans and masks, handle turns,
and read settings. These rules apply to the supported navigation designs.
