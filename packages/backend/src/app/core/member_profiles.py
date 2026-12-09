"""アカウントの権限とは独立して、利用者のプロフィールを読み書きする。"""

import re
from collections.abc import Iterable
from itertools import batched

from sqlalchemy import select, tuple_
from tsugite_db.models import Affiliation, Member, MemberProfile, now

INVITATION_EMAIL = r"^[^\s@/]+@[^\s@/]+\.[^\s@/]+$"
NAME_FIELDS = ("full_name", "display_name")


def directory_fields(row, account=None):
    if account and account.deleted:
        return dict(email=None, full_name=None, display_name=None)
    email = row.email if row else None
    if (
        (row is None or row.email_synced_at is None)
        and account
        and account.role in {"consumer", "provider", ""}
        and re.fullmatch(INVITATION_EMAIL, account.username)
    ):
        email = account.username
    return dict(
        email=email,
        full_name=row.full_name if row else None,
        display_name=row.display_name if row else None,
    )


def directory_profiles(db, subjects: Iterable[str]):
    return {
        row.subject: row
        for batch in batched(set(subjects), 500)
        for row in db.scalars(select(MemberProfile).where(MemberProfile.subject.in_(batch)))
    }


def directory_accounts(db, subjects: Iterable[str]):
    return {
        row.subject: row
        for batch in batched(set(subjects), 500)
        for row in db.scalars(select(Member).where(Member.subject.in_(batch)))
    }


def excluded_directory_members(db, candidates: list[tuple[str, str]]):
    """外部名簿の候補に限り、削除済みの人と既存・解除済みの所属を照合する。"""
    deleted = set()
    assigned = set()
    for batch in batched(candidates, 400):
        subjects = {subject for subject, _ in batch}
        deleted.update(
            db.scalars(
                select(Member.subject).where(Member.deleted.is_(True), Member.subject.in_(subjects))
            )
        )
        assigned.update(
            db.execute(
                select(Affiliation.subject, Affiliation.unit_id).where(
                    tuple_(Affiliation.subject, Affiliation.unit_id).in_(batch)
                )
            )
        )
    return deleted, assigned


def forget_profile(db, subject):
    row = db.get(MemberProfile, subject)
    if row is None:
        db.add(MemberProfile(subject=subject))
    else:
        for field in (*NAME_FIELDS, "email", "email_synced_at"):
            setattr(row, field, None)
        # Write even an empty profile to conflict with concurrent edits by this subject.
        row.revision += 1


def set_directory_email(row, email):
    if row.email_synced_at is not None and row.email == email:
        return False
    row.email, row.email_synced_at = email, now()
    return True
