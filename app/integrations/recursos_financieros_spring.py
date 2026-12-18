"""Consulta de solo lectura al presupuesto aprobado de SPRING."""
from app.domain.recursos_financieros import RecursoFinanciero
from app.integrations.erp import get_erp_connection


SQL = """
SELECT DISTINCT RTRIM(b.CentroCosto) centro_costo, RTRIM(c.LocalName) centro_nombre,
    RTRIM(b.Referencia02) clasificador, cl.DescripcionLocal clasificador_nombre,
    RTRIM(b.ReferenciaFiscal03) fuente_financiamiento, fu.DescripcionLocal fuente_nombre,
    RTRIM(b.CuentaContable) cuenta_contable, RTRIM(a.LocalName) cuenta_nombre,
    RTRIM(b.Proyecto) cod_proyecto, RTRIM(af.EnglishName) proyecto_nombre,
    RTRIM(b.ReferenciaFiscal01) componente, co.DescripcionLocal componente_nombre
FROM dbo.BU_Presupuesto b
JOIN dbo.AC_CostCenterMst c ON c.CostCenter=b.CentroCosto AND c.Status='A'
JOIN dbo.accountmst a ON a.Account=b.CuentaContable
LEFT JOIN dbo.afemst af ON af.Afe=b.Proyecto
OUTER APPLY (
 SELECT TOP 1 RTRIM(r.DescripcionLocal) DescripcionLocal FROM dbo.AC_ReferenciaFiscal r
 WHERE r.CompaniaSocio=b.CompaniaSocio AND r.Ano=b.Ano AND r.Estado='A'
 AND r.TipoReferenciaFiscal='01' AND r.ReferenciaFiscal=b.ReferenciaFiscal01
 ORDER BY r.Version DESC
) co
OUTER APPLY (
 SELECT TOP 1 RTRIM(r.DescripcionLocal) DescripcionLocal FROM dbo.AC_ReferenciaFiscal r
 WHERE r.CompaniaSocio=b.CompaniaSocio AND r.Ano=b.Ano AND r.Estado='A'
 AND r.TipoReferenciaFiscal='02' AND r.ReferenciaFiscal=b.Referencia02
 ORDER BY r.Version DESC
) cl
OUTER APPLY (
 SELECT TOP 1 RTRIM(r.DescripcionLocal) DescripcionLocal FROM dbo.AC_ReferenciaFiscal r
 WHERE r.CompaniaSocio=b.CompaniaSocio AND r.Ano=b.Ano AND r.Estado='A'
 AND r.TipoReferenciaFiscal='03' AND r.Nivel='02'
 AND r.ReferenciaFiscal=b.ReferenciaFiscal03 ORDER BY r.Version DESC
) fu
WHERE b.Ano=%s AND b.Estado='AP' AND b.CompaniaSocio=%s
AND NULLIF(RTRIM(b.Referencia02),'') IS NOT NULL
AND NULLIF(RTRIM(b.ReferenciaFiscal03),'') IS NOT NULL
AND cl.DescripcionLocal IS NOT NULL AND fu.DescripcionLocal IS NOT NULL
ORDER BY centro_costo,clasificador,fuente_financiamiento,cuenta_contable
"""


def consultar(anio: int) -> tuple[RecursoFinanciero, ...]:
    connection = get_erp_connection()
    try:
        cursor = connection.cursor(as_dict=True)
        cursor.execute("SELECT DISTINCT CompaniaSocio FROM dbo.BU_Presupuesto WHERE Ano=%s AND Estado='AP'", (str(anio),))
        companias = cursor.fetchall()
        if len(companias) != 1:
            raise ValueError('El presupuesto requiere identificar una compañía única.')
        cursor.execute(SQL, (str(anio), companias[0]['CompaniaSocio']))
        return tuple(RecursoFinanciero(**{key: str(value or '').strip() for key, value in row.items()})
                     for row in cursor.fetchall())
    finally:
        connection.close()
