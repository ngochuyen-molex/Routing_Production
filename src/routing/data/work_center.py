"""Work center queries (CRHD)."""
from routing.core.config import PLANT
from routing.core.db import query

# Same query as the Power Query in the former Eff_Util_workcenter.xlsx: the SNGEFF / SNGUTL
# formula parameters can sit in any of the six CRHD parameter slots.
SQL_EFFICIENCY_UTILIZATION = """
    SELECT
        TRIM(c.ARBPL) AS WORK_CENTER,
        CASE
            WHEN c.PAR01 = 'SNGEFF' THEN c.PARV1
            WHEN c.PAR02 = 'SNGEFF' THEN c.PARV2
            WHEN c.PAR03 = 'SNGEFF' THEN c.PARV3
            WHEN c.PAR04 = 'SNGEFF' THEN c.PARV4
            WHEN c.PAR05 = 'SNGEFF' THEN c.PARV5
            WHEN c.PAR06 = 'SNGEFF' THEN c.PARV6
        END AS EFFICIENCY,
        CASE
            WHEN c.PAR01 = 'SNGUTL' THEN c.PARV1
            WHEN c.PAR02 = 'SNGUTL' THEN c.PARV2
            WHEN c.PAR03 = 'SNGUTL' THEN c.PARV3
            WHEN c.PAR04 = 'SNGUTL' THEN c.PARV4
            WHEN c.PAR05 = 'SNGUTL' THEN c.PARV5
            WHEN c.PAR06 = 'SNGUTL' THEN c.PARV6
        END AS UTILIZATION
    FROM MLX_DATALAKE.MLX_SAP_ECC.CRHD c
    WHERE c.WERKS = %s
        AND c.DW_SOFT_DELETE_FLAG = 0
        AND (c.LVORM IS NULL OR TRIM(c.LVORM) = '')
        AND TRIM(c.ARBPL) != ''
    ORDER BY c.ARBPL
"""


def efficiency_utilization(conn, plant=PLANT):
    """Resource efficiency / utilization (CRHD formula parameters SNGEFF / SNGUTL) of every active
    work center. Columns: WORK_CENTER, EFFICIENCY, UTILIZATION (None when the parameter is not set).
    Used by: opc/add_tpm.load_efficiency_lookup (opc add-tpm and the routing cycle time columns)"""
    return query(conn, SQL_EFFICIENCY_UTILIZATION, [plant])
