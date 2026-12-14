use ComisionesFacturas
select  anio as año, mes ,quincena, fechaAperturaVendedor, fechaLimiteVendedor from calendarioCierres


select nombreAgente, correo from v_listAgentesComisiones where estatus = 'ALTA'