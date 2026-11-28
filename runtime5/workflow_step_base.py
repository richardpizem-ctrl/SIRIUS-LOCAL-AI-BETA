class WorkflowStepBase:
    """
    Base class for all workflow steps in Runtime 5.x.
    Provides a consistent interface.
    """

    def __init__(self, name="BASE_STEP"):
        self.name = name

    def execute(self, runtime, *args, **kwargs):
        raise NotImplementedError("Workflow step must implement execute()")
