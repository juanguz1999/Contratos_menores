from datetime import datetime, timedelta

from _qa_datos import BaseQA
from app.models import HistorialEstado
from app.services.devolucion_expediente import destinatario


class DestinatarioDevolucion(BaseQA):
    def test_devuelve_al_ultimo_remitente_y_no_al_analista_ni_al_aprobador(self):
        creador = self.usuario("USUARIO")
        remitente = self.usuario("USUARIO")
        analista = self.usuario("ANALISTA_COMPRAS")
        aprobador = self.usuario("GERENTE_GENERAL")
        expediente = self.expediente(creador, "PENDIENTE_ENVIO_APROBACION", analista)
        ahora = datetime.now()
        for actor, antes, despues, fecha in [
            (creador, "PENDIENTE_ENVIO_APROBACION", "PENDIENTE_APROBACION", ahora-timedelta(days=2)),
            (remitente, "PENDIENTE_ENVIO_APROBACION", "PENDIENTE_APROBACION", ahora-timedelta(days=1)),
            (aprobador, "PENDIENTE_APROBACION", "PENDIENTE_ENVIO_APROBACION", ahora),
        ]:
            self.db.add(HistorialEstado(expediente_id=expediente.id, usuario_id=actor.id,
                estado_anterior=antes, estado_nuevo=despues, fecha_cambio=fecha))
        self.db.commit()
        self.assertEqual(destinatario(self.db, expediente.id).id, remitente.id)

    def test_sin_envio_no_inventa_un_remitente(self):
        usuario = self.usuario("USUARIO")
        expediente = self.expediente(usuario)
        self.assertIsNone(destinatario(self.db, expediente.id))

    def test_decision_envia_el_aviso_al_remitente(self):
        from unittest.mock import AsyncMock, patch
        from app.models import ConfiguracionAprobacionPaso
        from app.routes.web import revision
        remitente = self.usuario("USUARIO")
        analista = self.usuario("ANALISTA_COMPRAS")
        aprobador = self.usuario("GERENTE_GENERAL")
        self.db.query(ConfiguracionAprobacionPaso).delete(synchronize_session=False)
        self.db.add(ConfiguracionAprobacionPaso(orden=1, rol="GERENTE_GENERAL"))
        expediente = self.expediente(remitente, "PENDIENTE_APROBACION", analista)
        self.db.add(HistorialEstado(expediente_id=expediente.id, usuario_id=remitente.id,
            estado_anterior="PENDIENTE_ENVIO_APROBACION", estado_nuevo="PENDIENTE_APROBACION"))
        self.db.commit()
        aviso = AsyncMock(return_value=True)
        with patch.object(revision, "_enviar_aviso_registrado", aviso):
            response = self.cliente(aprobador.correo).post(
                f"/expedientes/{expediente.id}/decision-aprobacion",
                data={"decision": "DEVOLVER_CON_OBSERVACIONES", "observaciones": "Precisar el alcance."})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(aviso.await_args.args[4], [remitente.correo])
        self.db.refresh(expediente)
        self.assertEqual(expediente.estado, "PENDIENTE_ENVIO_APROBACION")
