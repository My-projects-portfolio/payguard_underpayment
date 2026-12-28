"""Save Mia, one pay check and 4 made-up payslips, then read them back."""

from payguard.db.repository import (
    add_document,
    create_request,
    create_user,
    get_user_by_email,
    list_requests,
)
from payguard.db.session import session_scope
from payguard.domain.enums import DocumentKind, RequestType

EMAIL = "mia@example.com"

# 1. Save: everything in this block is saved together, or not at all.
with session_scope() as session:
    if get_user_by_email(session, EMAIL) is None:
        mia = create_user(session, email=EMAIL, password_hash="not-a-real-hash")  # noqa: S106
        check = create_request(
            session, user=mia, request_type=RequestType.CHECK, award_code="MA000004"
        )
        for week in range(1, 5):
            add_document(
                session,
                request=check,
                kind=DocumentKind.PAYSLIP,
                filename=f"payslip-week-{week}.pdf",
                content=f"made-up payslip {week}".encode(),
                storage_path=f"uploads/payslip-week-{week}.pdf",
            )
        print("Saved Mia")
    else:
        print("Mia is already saved")

# 2. Read: a new session, so this really comes from payguard.db.
with session_scope() as session:
    user = get_user_by_email(session, EMAIL)
    if user is not None:
        for request in list_requests(session, user.id):
            print("5.7 OK", user.email, request.type.value, request.status.value)
            print("documents:", sorted(d.filename for d in request.documents))
