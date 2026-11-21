"""Small AADL models shared by native code-generation tests."""
from robotransform.aadl.model import (
    AADLPackage,
    Assignment,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    BehaviorVariable,
    ComponentType,
    ConditionGuard,
    Connection,
    ConnectionEndpoint,
    DataField,
    ElseGuard,
    Port,
    ProcessImplementation,
    Receive,
    Send,
    Subcomponent,
    SystemImplementation,
    ThreadImplementation,
)


def example_model():
    package = AADLPackage("RedisExample")
    package.public_types["Inner"] = ComponentType(name="Inner", category="data", data_fields=[
        DataField("number", "Base_Types::Integer")])
    package.public_types["Packet"] = ComponentType(name="Packet", category="data", data_fields=[
        DataField("inner", "Inner")])

    def thread(name, ports, variables, states, transitions):
        package.public_types[name] = ComponentType(name=name, category="thread", features={
            port: Port(port, direction, "event_data", "Base_Types::Integer")
            for port, direction in ports.items()
        })
        package.public_implementations[name + ".impl"] = ThreadImplementation(
            name=name + ".impl", type_name=name,
            behavior=BehaviorSpecification(
                variables=[BehaviorVariable(variable, "Base_Types::Integer") for variable in variables],
                states=states, transitions=transitions))

    thread("Client", {"request": "out", "reply": "in", "done": "out"},
           ["count", "result"],
           [BehaviorState("Start", initial=True, entry_actions=[
               Assignment("count", "count + 1"), Send("request", "7"),
               Receive("reply", "result"), Send("done", "result")])], [])
    thread("Knowledge", {"request": "in", "reply": "out"}, ["stored"],
           [BehaviorState("Wait", initial=True)],
           [BehaviorTransition("Wait", "Wait", ConditionGuard(dispatch_events=["request"]),
                               [Receive("request", "stored"), Send("reply", "stored + 1")])])
    thread("Observer", {"done": "in"}, ["seen"],
           [BehaviorState("Wait", initial=True), BehaviorState("Finished")],
           [BehaviorTransition("Wait", "Finished", ConditionGuard(dispatch_events=["done"]),
                               [Receive("done", "seen")])])
    package.public_types["Recorder"] = ComponentType(name="Recorder", category="thread", features={
        "packet": Port("packet", "in", "event_data", "Packet")})
    package.public_implementations["Recorder.impl"] = ThreadImplementation(
        name="Recorder.impl", type_name="Recorder", behavior=BehaviorSpecification(
            variables=[BehaviorVariable("saved", "Packet")],
            states=[BehaviorState("Wait", initial=True), BehaviorState("Finished")],
            transitions=[BehaviorTransition("Wait", "Finished", ConditionGuard(dispatch_events=["packet"]),
                                            [Receive("packet", "saved")])]))
    package.public_types["Root"] = ComponentType(name="Root", category="system", features={
        "request": Port("request", "in", "event_data", "Base_Types::Integer"),
        "done": Port("done", "out", "event_data", "Base_Types::Integer"),
        "packet": Port("packet", "in", "event_data", "Packet"),
    })
    package.public_types["Relay"] = ComponentType(name="Relay", category="process", features={
        "incoming": Port("incoming", "in", "event_data", "Base_Types::Integer"),
        "outgoing": Port("outgoing", "out", "event_data", "Base_Types::Integer"),
    })
    package.public_implementations["Relay.impl"] = ProcessImplementation(
        name="Relay.impl", type_name="Relay", connections=[
            Connection("through", ConnectionEndpoint("incoming"), ConnectionEndpoint("outgoing"))])
    package.public_implementations["Root.impl"] = SystemImplementation(
        name="Root.impl", type_name="Root", subcomponents={
            name: Subcomponent(name, "thread", classifier)
            for name, classifier in [("client", "Client"), ("knowledge", "Knowledge"),
                                     ("observer1", "Observer"), ("observer2", "Observer"), ("recorder", "Recorder")]
        }, connections=[
            Connection("record", ConnectionEndpoint("packet"), ConnectionEndpoint("packet", "recorder")),
            Connection("external", ConnectionEndpoint("request"), ConnectionEndpoint("request", "knowledge")),
            Connection("export", ConnectionEndpoint("done", "client"), ConnectionEndpoint("done")),
            Connection("request", ConnectionEndpoint("request", "client"), ConnectionEndpoint("request", "knowledge")),
            Connection("reply", ConnectionEndpoint("reply", "knowledge"), ConnectionEndpoint("reply", "client")),
            Connection("first", ConnectionEndpoint("done", "client"), ConnectionEndpoint("done", "observer1")),
            Connection("relay", ConnectionEndpoint("done", "client"), ConnectionEndpoint("incoming", "relay")),
            Connection("second", ConnectionEndpoint("outgoing", "relay"), ConnectionEndpoint("done", "observer2")),
        ])
    package.public_implementations["Root.impl"].subcomponents["relay"] = Subcomponent("relay", "process", "Relay")
    return package


def nested_model():
    model = AADLPackage("RedisExample")
    model.public_types["Probe"] = ComponentType(name="Probe", category="thread", features={
        "go": Port("go", "in", "event_data", "Base_Types::Integer")})
    duplicate_entry = Assignment("counter", "counter + 10000")
    model.public_implementations["Probe.impl"] = ThreadImplementation(
        name="Probe.impl", type_name="Probe", behavior=BehaviorSpecification(
            variables=[BehaviorVariable("counter", "Base_Types::Integer"),
                       BehaviorVariable("value", "Base_Types::Integer")],
            initial_state="Parent__Waiting", states=[
                BehaviorState("Parent", entry_actions=[Assignment("counter", "counter + 1")],
                              exit_actions=[Assignment("counter", "counter + 1000")]),
                BehaviorState("Parent__Waiting", entry_actions=[Assignment("counter", "counter + 10")],
                              exit_actions=[Assignment("counter", "counter + 100")]),
                BehaviorState("Parent__Done", entry_actions=[duplicate_entry],
                              exit_actions=[Assignment("counter", "counter + 100")]),
                BehaviorState("Finished", entry_actions=[Assignment("counter", "counter + 1")]),
            ], transitions=[
                BehaviorTransition("Parent__Waiting", "Parent__Done", ConditionGuard(dispatch_events=["go"]),
                                   [Receive("go", "value"), duplicate_entry]),
                BehaviorTransition("Parent__Done", "Finished", ElseGuard(),
                                   [Assignment("counter", "999999")]),
                BehaviorTransition("Parent__Done", "Finished", ConditionGuard(condition="value > 0"),
                                   [Assignment("counter", "counter + 100000")]),
            ]))
    return model


def implementation_selection_model(selection, reverse=False):
    package = AADLPackage('Selection', public_types={
        'Root': ComponentType('Root', 'system'), 'Worker': ComponentType('Worker', 'thread'),
    })
    package.public_implementations['Root.impl'] = SystemImplementation(
        name='Root.impl', type_name='Root', subcomponents={
            'worker': Subcomponent('worker', 'thread', 'Worker', selection),
        })
    for name in (['fast', 'slow'] if reverse else ['slow', 'fast']):
        package.public_implementations['Worker.' + name] = ThreadImplementation(
            name='Worker.' + name, type_name='Worker', behavior=BehaviorSpecification(
                states=[BehaviorState(name, initial=True)]))
    return package
