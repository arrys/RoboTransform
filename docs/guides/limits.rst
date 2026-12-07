What RoboTransform can’t do
===========================

- **Enforce deadlines or run during actions on composite states.** Fully
  generated mode supports waits, elapsed-time clocks, and during actions
  on simple states. During actions inside operation definitions are
  unsupported. See :doc:`rpclpy` for scheduling details.
- **Deliver every signal or value.** Redis keeps the latest shared value.
  If a sender writes twice before the receiver checks, the receiver may
  only see the second value. A disconnected receiver can miss signals.
- **Write code for your hardware.** You supply the code that reads sensors,
  drives motors, or does anything else specific to your robot. RoboTransform
  can :doc:`mark where that code goes <rpclpy>` and keep your edits when you
  generate the files again.
- **Generate Python from arbitrary AADL.** The generator supports the
  exported AADL directory, ``model.aadl.json``, and AADL package objects
  passed through the Python API. See :doc:`/reference/pipeline`.

The tests cover specific examples. How closely the generated program
follows your design depends on which features the design uses.
