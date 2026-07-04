from emails.hr_finder import generate_application_email


class EmailTool:

    def __init__(self, hermes):

        self.hermes = hermes

    def run(self, data):

        return generate_application_email(

            data["name"],

            data["role"],

            data["company"],

            data["skills"]

        )