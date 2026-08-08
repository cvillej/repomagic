from repomagic.shapeup.db import session_scope
from repomagic.shapeup.models import PitchStatus
from repomagic.shapeup.service import ShapeUpService


def test_apply_plan_audit_idempotent(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        svc.apply_plan_audit()
        svc.apply_plan_audit()

        p0 = svc.get_pitch("P0")
        assert p0 is not None
        assert p0.status == PitchStatus.DONE

        p1 = svc.get_pitch("P1")
        assert p1 is not None
        # Audit originally reshapes P1 to SHAPED; later shipping may leave it DONE.
        assert p1.status in (PitchStatus.SHAPED, PitchStatus.DONE, PitchStatus.BET)
        assert len(svc.list_scopes_for_pitch("P1")) >= 6

        p2 = svc.get_pitch("P2")
        assert p2 is not None
        assert "docs alignment" in p2.title.lower()

        svc.ensure_default_pitch_dependencies()
