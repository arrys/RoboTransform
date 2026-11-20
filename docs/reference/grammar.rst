RoboChart grammar
=================

RoboChart files end in ``.rct``. A file starts with a package declaration.
A package can define types, interfaces, controllers, and state machines.
Use ``import`` to refer to names in another package.

Types and interfaces
--------------------

This package defines a record for a goal, events that can carry data, and
a function with rules for its input and result.

.. literalinclude:: ../../tests/fixtures/models/artificial/03_interfaces_functions.rct
   :language: text

States and events
-----------------

This package defines a state machine that starts in ``Idle``. The
``start`` event can move it to ``Moving`` when the speed is zero.

.. literalinclude:: ../../tests/fixtures/models/artificial/04_state_machine_basics.rct
   :language: text

See :doc:`states` for nested states and :doc:`types` for more type examples.
For the exact rules RoboTransform accepts, read its
:download:`textX grammar <../../src/robotransform/frontend/robochart.tx>`.
The original language definitions are also available as downloads:

- :download:`Xtext grammar <language/robochart.xtext>`
- :download:`Ecore metamodel <language/robochart.ecore>`
