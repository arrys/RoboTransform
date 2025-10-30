import io
import sys
import arklog
from pathlib import Path
from pyecore.utils import dispatch
from pyecore.resources import ResourceSet, URI
from pyecore.resources.xmi import XMIResource
from robotransform.ecore.robochart import RCPackage

try:
    from robotransform.ecore import robochart
except ImportError:
    arklog.error("\n".join([
        "Generate robochart ecore static package before running.",
        "Do this by running 'inv ecore' at the project root."
    ]))
    sys.exit(9)


class PackageExtractor:
    @dispatch
    def visit(self, node):
        if node is None:
            arklog.warning(f"Empty node")
            return
        arklog.warning(f"{node.eClass.name:<20}{type(node)}.")
        raise NotImplementedError
#     @visit.register(fpt.L1)
#     def visit_level_1_relation(self, node: fpt.L1):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         relation = internal.Level1Relation(
#             source=self.visit(node.source),
#             target=self.visit(node.destination),
#             description=str(node.description) if node.description else "",
#         )
#         self.visited[id(node)] = relation
#         return relation
#
#     @visit.register(fpt.L1_Signed)
#     def visit_level_1_signed_relation(self, node: fpt.L1_Signed):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         relation = internal.Level1SignedRelation(
#             source=self.visit(node.source),
#             target=self.visit(node.destination),
#             description=str(node.description) if node.description else "",
#             sign=str(node.sign),
#         )
#         self.visited[id(node)] = relation
#         return relation
#
#     @visit.register(fpt.L1_Fuzzy)
#     def visit_level_1_fuzzy_relation(self, node: fpt.L1_Fuzzy):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         relation = internal.Level1FuzzyRelation(
#             source=self.visit(node.source),
#             target=self.visit(node.destination),
#             description=str(node.description) if node.description else "",
#             sign=str(node.sign),
#             value=node.fuzzyValue,
#         )
#         self.visited[id(node)] = relation
#         return relation
#
#
#     @visit.register(fpt.L2)
#     def visit_level_2_relation(self, node: fpt.L2):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         relation = internal.Level2Relation(
#             source=self.visit(node.source),
#             target=self.visit(node.destination),
#             description=str(node.description) if node.description else "",
#             sensitivity=node.sensitivityValue,
#         )
#         self.visited[id(node)] = relation
#         return relation
#
#     @visit.register(fpt.Requires)
#     def visit_requires(self, node: fpt.Requires):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         requires = internal.Requires(
#             source=self.visited.get(id(node.source), self.visit(node.source)),
#             target=self.visited.get(id(node.destination), self.visit(node.destination)),
#         )
#         self.visited[id(node)] = requires
#         return requires
#
#     @visit.register(fpt.Satisfies)
#     def visit_satisfies(self, node: fpt.Satisfies):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         satisfies = internal.Satisfies(
#             performance_value=self.visit(node.performanceValue),
#             target_property=self.visit(node.property),
#             description=str(node.description) if not node.description else "",
#         )
#         self.visited[id(node)] = satisfies
#         return satisfies
#
#     @visit.register(fpt.DesignParameter)
#     def visit_design_parameter(self, node: fpt.DesignParameter):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         design_parameter = internal.DesignParameter(
#             name=str(node.name),
#             unit=str(node.unit), # TODO This is '-' if not present
#             description=str(node.description) if node.description else "",
#             value_type=str(node.valueType), # TODO Use enum for this (DISCRETE,...) like -> goal=Goal.MINIMIZE if str(node.goal).lower() == str(Goal.MINIMIZE).lower() else Goal.MAXIMIZE,
#
#             min_value=float(node.minValue) if node.eIsSet("minValue") else None,
#             max_value=float(node.maxValue) if node.eIsSet("maxValue") else None,
#             initial_value=float(node.initialValue) if node.eIsSet("initialValue") else None,
#             step_size=float(node.stepSize) if node.eIsSet("stepSize") else None,
#             value_options=[float(value) for value in node.valueList],
#             selected_value=float(node.selectedValue),
#         )
#         self.visited[id(node)] = design_parameter
#         return design_parameter
#
#     @visit.register(fpt.PerformanceValue)
#     def visit_performance_value(self, node: fpt.PerformanceValue):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         ef = internal.EvaluationFunction() if node.evaluationFunction is None else self.visit(node.evaluationFunction)
#         performance_value = internal.PerformanceValue(
#             name=str(node.name),
#             description=str(node.description) if node.description else "",
#             unit=str(node.unit),
#             value=str(node.value) if node.eIsSet("value") else None,
#             goal=internal.Goal.MINIMIZE if str(node.goal).lower() == str(internal.Goal.MINIMIZE).lower() else internal.Goal.MAXIMIZE,
#             evaluation_function=ef,
#         )
#         self.visited[id(node)] = performance_value
#         return performance_value
#
#     @visit.register(fpt.EvaluationFunction)
#     def visit_evaluation_function(self, node: fpt.EvaluationFunction):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         evaluation_function = internal.EvaluationFunction(expression=html.unescape(node.expression))
#         self.visited[id(node)] = evaluation_function
#         return evaluation_function
#
#     @visit.register(fpt.Property)
#     def visit_property(self, node: fpt.Property):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         self.visited[id(node)] = internal.Property(
#             name=str(node.name),
#             description=str(node.description),
#             state=bool(node.state),
#             in_domains=[str(engineering_domain.domainName) for engineering_domain in node.isPropertyOfDomain],
#         )
#         return self.visited.get(id(node))
#
#     @visit.register(fpt.DomainModel)
#     def visit_domain_model(self, node: fpt.DomainModel):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         domain_model = internal.DomainModel(
#             name=str(node.name),
#             description=str(node.description) if node.description else "",
#         )
#         self.visited[id(node)] = domain_model
#         # We don't like infinite loops. Se we set these now.
#         # self.visited.get(id(node)).domain = self.visit(node.isDomainModelOfDomain) # TODO We only set the name as a reference or we'll end up looping when iterating over this
#         self.visited.get(id(node)).domain = str(node.isDomainModelOfDomain.domainName)
#         self.visited.get(id(node)).components = [self.visit(component) for component in node.hasComponent]
#         self.visited.get(id(node)).performance_values = [self.visit(pv) for pv in node.hasPerformanceValue]
#         return self.visited.get(id(node))
#
#     @visit.register(fpt.DependencyModel)
#     def visit_design_problem(self, node: fpt.DependencyModel):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         influence_relations = [self.visit(relation) for relation in node.hasInfluenceRelation]
#         domain_models = [self.visit(domain) for domain in node.hasDomainModel]
#         dependency_model = internal.DependencyModel(
#             name=str(node.name),
#             description=str(node.description),
#             domain_models=domain_models,
#             influence_relations=influence_relations,
#         )
#         self.visited[id(node)] = dependency_model
#         return dependency_model
#
#     @visit.register(fpt.Component)
#     def visit_component(self, node: fpt.Component):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         component = internal.Component(
#             name=str(node.name),
#             prefix=str(node.prefix),
#             description=str(node.description),
#             design_parameters=[self.visit(parameter) for parameter in node.hasDesignParameter]
#         )
#         self.visited[id(node)] = component
#         return component
#
#     @visit.register(fpt.PropertyOntology)
#     def visit_property_ontology(self, node: fpt.PropertyOntology):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         properties = [self.visit(prop) for prop in node.hasProperty]
#         property_ontology = internal.PropertyOntology(
#             name=str(node.name),
#             description=str(node.description),
#             requires=[self.visit(requires) for requires in node.hasRequires],
#             properties=properties,
#         )
#         self.visited[id(node)] = property_ontology
#         return property_ontology
#
#     @visit.register(fpt.EngineeringDomain)
#     def visit_engineering_domain(self, node: fpt.EngineeringDomain):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         domain_properties = [self.visit(domain_property) for domain_property in node.containsProperty]
#         domain_model = self.visit(node.containsDomainModel) if node.containsDomainModel else None
#         engineering_domain = internal.EngineeringDomain(
#             name=str(node.domainName),
#             contains_properties=domain_properties,
#             contains_domain_model=domain_model,
#         )
#         self.visited[id(node)] = engineering_domain
#         return engineering_domain
#
#     @visit.register(fpt.DesignProblem)
#     def visit_design_problem(self, node: fpt.DesignProblem):
#         if id(node) in self.visited.keys():
#             return self.visited.get(id(node))
#         design_problem = internal.DesignProblem(
#             name=str(node.name) if node.name else "",
#             description=str(node.description) if node.description else "",
#             project=str(node.project) if node.project else "",
#             author=str(node.author) if node.author else "",
#             tool_version=str(node.toolVersion) if node.toolVersion else "",
#             model_version=str(node.modelVersion) if node.modelVersion else "",
#         )
#         self.visited[id(node)] = design_problem
#         dependency_model = self.visit(node.hasDependencyModel) if node.hasDependencyModel else None
#         property_ontology = self.visit(node.hasPropertyOntology) if node.hasPropertyOntology else None
#         engineering_domains = [self.visit(ed) for ed in node.hasEngineeringDomain]
#         satisfies = [self.visit(fpt_s) for fpt_s in node.hasSatisfies]
#         # We don't like infinite loops. Se we set these now.
#         self.visited[id(node)].dependency_model = dependency_model
#         self.visited[id(node)].property_ontology = property_ontology
#         self.visited[id(node)].engineering_domains = engineering_domains
#         self.visited[id(node)].satisfies = satisfies
#         return self.visited.get(id(node))

# Hack to allow in memory loading
# Used in the string version of the loading methods
class MemoryURI(URI):
    def __init__(self, stream: io.BytesIO):
        super().__init__("")
        self.__stream = stream
        self._protocol = None
        self._extension = "xmi"
        self.plain = ""

    def create_instream(self):
        return self.__stream

    def close_stream(self):
        pass


class EcoreImporter:
    def __init__(self, meta_model_path: Path = Path(__file__).absolute().parent.parent.parent / Path("docs/static/models/robochart.ecore")):
        self.meta_model_path = meta_model_path

    def load(self, source: Path | str | bytes, convert: bool = True):
        # Distinguish between loading from a file or from a string
        data = source.decode("utf-8") if isinstance(source, bytes) else source
        data = Path(data) if isinstance(data, str) else data # TODO This might error out as even if the its str it could be the content
        resources = ResourceSet()
        resources.metamodel_registry[robochart.nsURI] = robochart
        source = MemoryURI(io.BytesIO(data.encode("utf-8"))) if isinstance(data, str) else URI(str(data.absolute()))
        resource: XMIResource = resources.get_resource(source)
        package: robochart.RCPackage = resource.contents[0]
        if not convert:
            return package
        return PackageExtractor().visit(package)
