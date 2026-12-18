"""Fase 1.1: PRAGMA de SQLite y escrituras concurrentes sin 'database is locked'."""
import threading

from app import db
from app.models import Notificacion, User
from tests.conftest import ADMIN


def test_pragmas_activos(app):
    with app.app_context():
        assert db.session.execute(db.text('PRAGMA journal_mode')).scalar() == 'wal'
        assert db.session.execute(db.text('PRAGMA busy_timeout')).scalar() >= 5000
        assert db.session.execute(db.text('PRAGMA synchronous')).scalar() == 1  # NORMAL


def test_escrituras_concurrentes(app):
    hilos, escrituras = 6, 25
    errores = []
    with app.app_context():
        uid = db.session.query(User).filter_by(username=ADMIN[0]).one().id

    def trabajador(n):
        with app.app_context():
            for i in range(escrituras):
                try:
                    db.session.add(Notificacion(usuario_id=uid, mensaje=f'hilo {n}-{i}', tipo='prueba'))
                    db.session.commit()
                    db.session.query(Notificacion).filter_by(tipo='prueba').count()
                except Exception as e:  # noqa: BLE001 - se recogen para el assert
                    db.session.rollback()
                    errores.append(repr(e))
            db.session.remove()

    ts = [threading.Thread(target=trabajador, args=(n,)) for n in range(hilos)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

    assert errores == []
    with app.app_context():
        assert db.session.query(Notificacion).filter_by(tipo='prueba').count() == hilos * escrituras
