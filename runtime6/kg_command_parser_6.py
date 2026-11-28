# kg_command_parser_6.py
# SIRIUS LOCAL AI – KG Command Parser 6.x
# Čistý parser pre KG príkazy, bez ReasoningEngine5, bez InputParser5

class KGCommandParser6:
    """
    Nový parser pre KG príkazy v SIRIUS 6.x.
    Úplne izolovaný od Runtime5 pipeline.
    """

    def __init__(self):
        # Mapovanie príkazov na workflow kroky
        self.command_map = {
            "add": "KG_ADD",
            "set": "KG_SET",
            "relate": "KG_RELATE",
            "get": "KG_GET",
            "delete": "KG_DELETE",
            "exists": "KG_EXISTS",
            "search": "KG_SEARCH",
            "unset": "KG_UNSET",
            "merge": "KG_MERGE",
            "export": "KG_EXPORT",
            "import": "KG_IMPORT",
            "backup": "KG_BACKUP",
            "restore": "KG_RESTORE",
        }

    def parse(self, text: str):
        """
        Hlavná funkcia parsera.
        Vstup: textový príkaz (napr. 'kg set tiger farba oranzova')
        Výstup: dict pre WorkflowEngine6
        """

        tokens = text.strip().split()

        # musí začínať na 'kg'
        if len(tokens) == 0 or tokens[0].lower() != "kg":
            return self._error("Not a KG command")

        if len(tokens) < 2:
            return self._error("Missing KG operation")

        operation = tokens[1].lower()

        if operation not in self.command_map:
            return self._error(f"Unknown KG operation '{operation}'")

        workflow_step = self.command_map[operation]

        # základná štruktúra
        result = {
            "intent": f"kg.{operation}",
            "workflow_step": workflow_step,
            "entity": None,
            "args": {}
        }

        # rozparsovanie argumentov podľa typu príkazu
        try:
            if operation == "add":
                result["entity"] = tokens[2]

            elif operation == "set":
                result["entity"] = tokens[2]
                result["args"]["key"] = tokens[3]
                result["args"]["value"] = tokens[4]

            elif operation == "relate":
                result["args"]["source"] = tokens[2]
                result["args"]["relation"] = tokens[3]
                result["args"]["target"] = tokens[4]
                result["entity"] = tokens[2]

            elif operation == "get":
                result["entity"] = tokens[2]
                result["args"]["key"] = tokens[3]

            elif operation == "delete":
                result["entity"] = tokens[2]

            elif operation == "exists":
                result["entity"] = tokens[2]

            elif operation == "search":
                result["entity"] = tokens[2]
                result["args"]["query"] = tokens[2]

            elif operation == "unset":
                result["entity"] = tokens[2]
                result["args"]["key"] = tokens[3]

            elif operation == "merge":
                result["args"]["source"] = tokens[2]
                result["args"]["target"] = tokens[3]
                result["entity"] = tokens[3]

            elif operation == "export":
                result["args"]["file"] = tokens[2]

            elif operation == "import":
                result["args"]["file"] = tokens[2]

            elif operation == "backup":
                # backup nemá argumenty
                pass

            elif operation == "restore":
                result["args"]["file"] = tokens[2]

        except IndexError:
            return self._error("Missing arguments for KG command")

        return result

    def _error(self, msg):
        return {
            "status": "error",
            "message": msg
        }
 
