from html import escape
from datetime import date
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_project_summary_pdf(project, folder, classification, calculations, route, tasks, referrals, attentions):
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=48,
        rightMargin=48,
        topMargin=50,
        bottomMargin=48,
        title=f'Resumen de {project.nombre}',
        author='Enlaces Institucionales ITS',
    )
    body = ParagraphStyle('summary-body', fontName='Helvetica', fontSize=8.5, leading=11)
    title = ParagraphStyle('summary-title', fontName='Times-Bold', fontSize=18, leading=22, textColor=colors.HexColor('#700020'), spaceAfter=12)
    section = ParagraphStyle('summary-section', fontName='Helvetica-Bold', fontSize=11, leading=14, textColor=colors.HexColor('#700020'), spaceBefore=10, spaceAfter=5)

    def paragraph(value):
        return Paragraph(escape(str(value or '—')).replace('\n', '<br/>'), body)

    story = []
    logo = Path(__file__).resolve().parents[2] / 'assets' / 'enlaces-institucionales.jpeg'
    if logo.exists():
        story.extend([Image(str(logo), width=72, height=72), Spacer(1, 8)])
    story.extend([
        Paragraph('Resumen del expediente emprendedor', title),
        paragraph(f'Proyecto: {project.nombre}'),
        paragraph(f'Etapa: {folder.etapa if folder else "registrado"} · Estado: {folder.estado if folder else "activo"}'),
        paragraph(f'Generado: {date.today().isoformat()}'),
    ])
    owner = project.propietario
    story.extend([
        Paragraph('Proyecto y responsable', section),
        Table(
            [
                [paragraph('Titular'), paragraph(owner.nombre if owner else 'No disponible')],
                [paragraph('Descripción'), paragraph(project.descripcion)],
                [paragraph('Producto o servicio'), paragraph(project.producto_servicio)],
                [paragraph('Próxima revisión'), paragraph(folder.proxima_revision if folder else None)],
            ],
            colWidths=[115, A4[0] - 96 - 115],
            style=TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LINEBELOW', (0, 0), (-1, -1), .3, colors.HexColor('#dddddd')),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ]),
        ),
    ])
    story.append(Paragraph('Clasificación', section))
    story.append(paragraph(
        f'Solicitada: {classification.tipo_solicitado}; sugerida: {classification.tipo_sugerido or "pendiente"}; '
        f'confirmada: {classification.tipo_confirmado or "pendiente"}; motivo: {classification.motivo_cambio or "—"}'
        if classification else 'Pendiente de captura.'
    ))
    story.append(Paragraph('Calculadora económica', section))
    if calculations:
        latest = calculations[-1]
        story.append(paragraph(
            f'Versión {latest.version}: ingreso {latest.ingreso_mensual}; costo total {latest.costo_total_mensual}; '
            f'utilidad {latest.utilidad_mensual}; margen {latest.margen_porcentaje}; '
            f'punto de equilibrio {latest.punto_equilibrio_unidades}; recuperación {latest.meses_recuperacion} meses; '
            f'semáforo {latest.semaforo}.'
        ))
        story.append(paragraph('Historial: ' + '; '.join(
            f'v{row.version} {row.creado_en.date().isoformat()} ({row.semaforo})' for row in calculations
        )))
    else:
        story.append(paragraph('Sin cálculos registrados.'))
    story.append(Paragraph('Ruta y evidencias', section))
    if route:
        rows = [[paragraph('Paso'), paragraph('Estado'), paragraph('Criterio / justificación')]]
        rows.extend([
            [
                paragraph(f'{catalog.clave} · {catalog.titulo}'),
                paragraph(state.estado),
                paragraph(state.justificacion or state.evidencia_texto or catalog.criterio_salida),
            ]
            for state, catalog in route
        ])
        story.append(Table(rows, colWidths=[155, 70, A4[0] - 96 - 225], repeatRows=1, style=TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f2e7eb')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dddddd')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ])))
    else:
        story.append(paragraph('La clasificación debe confirmarse para abrir la ruta.'))
    story.append(Paragraph('Tareas', section))
    if tasks:
        rows = [[paragraph('Tarea'), paragraph('Responsable'), paragraph('Fecha'), paragraph('Estado')]]
        rows.extend([
            [paragraph(task.titulo), paragraph(task.responsable_id), paragraph(task.fecha_objetivo), paragraph(task.estado)]
            for task in tasks
        ])
        story.append(Table(rows, colWidths=[180, 125, 70, A4[0] - 96 - 375], repeatRows=1, style=TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f2e7eb')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dddddd')),
        ])))
    else:
        story.append(paragraph('Sin tareas registradas.'))
    story.append(Paragraph('Canalizaciones', section))
    if referrals:
        rows = [[paragraph('Destino / necesidad'), paragraph('Fecha objetivo'), paragraph('Estado / resultado')]]
        rows.extend([
            [
                paragraph(f'{row.destino} · {row.tipo_necesidad}'),
                paragraph(row.fecha_objetivo),
                paragraph(f'{row.estado}: {row.resultado or row.motivo_cancelacion or "pendiente"}'),
            ]
            for row in referrals
        ])
        story.append(Table(rows, colWidths=[210, 80, A4[0] - 96 - 290], repeatRows=1, style=TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f2e7eb')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dddddd')),
        ])))
    else:
        story.append(paragraph('Sin canalizaciones registradas.'))
    story.append(Paragraph('Atenciones y seguimiento', section))
    if attentions:
        rows = [[paragraph('Fecha'), paragraph('Actividad'), paragraph('Resultado / siguiente acción'), paragraph('Revisión')]]
        rows.extend([
            [
                paragraph(item.fecha),
                paragraph(item.actividad),
                paragraph(item.resultado or item.siguiente_accion),
                paragraph(item.fecha_revision),
            ]
            for item in attentions
        ])
        story.append(Table(rows, colWidths=[55, 170, 190, A4[0] - 96 - 415], repeatRows=1, style=TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f2e7eb')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dddddd')),
        ])))
    else:
        story.append(paragraph('Sin atenciones registradas.'))
    story.append(Spacer(1, 10))
    story.append(paragraph('Documento informativo generado por el portal. No constituye asesoría fiscal, jurídica ni certificación institucional.'))
    document.build(story)
    return output.getvalue()
