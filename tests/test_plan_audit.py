from sqlalchemy import select

from repomagic.shapeup.models import Appetite, Pitch, PitchDependency, PitchStatus
from repomagic.shapeup.service import ShapeUpService


def test_apply_plan_audit_idempotent(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.apply_plan_audit()
    svc.apply_plan_audit()

    p0 = svc.get_pitch("P0")
    assert p0 is not None
    assert p0.status == PitchStatus.DONE

    p1 = svc.get_pitch("P1")
    assert p1 is not None
    assert p1.status in (PitchStatus.SHAPED, PitchStatus.DONE, PitchStatus.BET)
    assert len(svc.list_scopes_for_pitch("P1")) >= 6

    p2 = svc.get_pitch("P2")
    assert p2 is not None
    assert "docs alignment" in p2.title.lower()

    svc.ensure_default_pitch_dependencies()

    p12 = svc.get_pitch("P12")
    assert p12 is not None
    assert p12.appetite == Appetite.SMALL_BATCH
    assert svc.get_pitch("P16") is not None
    assert svc.get_pitch("P17") is not None
    assert svc.get_pitch("P18") is not None
    assert svc.get_pitch("P19") is not None

    labeled: set[tuple[str, str]] = set()
    for dep in shapeup_session.scalars(select(PitchDependency)).all():
        p = shapeup_session.get(Pitch, dep.pitch_id)
        d = shapeup_session.get(Pitch, dep.depends_on_pitch_id)
        assert p is not None and d is not None
        labeled.add((p.external_id or "", d.external_id or ""))
    assert ("P13", "P12") in labeled
    assert ("P18", "P14") in labeled
    assert ("P19", "P18") in labeled
    assert ("P16", "P19") in labeled
    assert ("P17", "P16") in labeled
    assert ("P16", "P14") not in labeled
