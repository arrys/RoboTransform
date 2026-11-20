What RoboTransform can’t do
===========================

- **Run timed actions.** The saved AADL model keeps timing details, and the
  readable AADL can show some of them as comments. Python generation stops
  if a design uses waits, clocks, timed conditions, deadlines, or actions
  that run during a state. The library used by the generated program has
  no way to schedule them.
- **Deliver every signal or value.** Redis keeps the latest shared value.
  If a sender writes twice before the receiver checks, the receiver may
  only see the second value. A disconnected receiver can miss signals.
- **Write code for your hardware.** You supply the code that reads sensors,
  drives motors, or does anything else specific to your robot. RoboTransform
  can :doc:`mark where that code goes <rpclpy>` and keep your edits when you
  generate the files again.
- **Generate Python from an ordinary AADL text file.** Use
  ``model.aadl.json`` or pass AADL objects from Python. The readable
  ``.aadl`` files show the parts of the design and how they connect.

The :doc:`verification reports </verification/results>` cover specific test
cases. How closely the generated program follows your design depends on
which features the design uses.
