class WorkflowStepContinue5:
    """
    Neutrálny workflow krok.
    Úlohou je iba povedať RuntimeCore5, že má pokračovať v autonómii.
    """

    def run(self, runtime, autonomy, parsed):
        # RuntimeCore5 očakáva presne tieto dva kľúče:
        # - status
        # - reason
        #
        # CONTINUE nesmie mať nič navyše, nesmie mať žiadne ďalšie polia,
        # nesmie vracať žiadne dáta, ktoré by workflow mohli interpretovať
        # ako nový krok alebo nový task.
        #
        # Toto je jediný správny návratový objekt.
        return {
            "status": "CONTINUE",
            "reason": "WorkflowContinue executed"
        }
