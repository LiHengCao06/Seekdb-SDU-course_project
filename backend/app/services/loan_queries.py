from ..repositories.loans import list_loans
from ..schemas import LoanPage


class LoanQueries:
    def __init__(self, database):
        self.database = database

    def list_mine(self, reader_id, *, page, page_size):
        return LoanPage.model_validate(list_loans(
            self.database, reader_id=reader_id, page=page, page_size=page_size,
        ))


def build(database, settings):
    return LoanQueries(database)
