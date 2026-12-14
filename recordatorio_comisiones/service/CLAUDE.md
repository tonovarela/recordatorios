# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Litoprocess "recordatorios": a daily job that emails each salesperson (vendedor) in status `ALTA` a reminder to authorize their commissions when today equals a `fechaAperturaVendedor` in the closing calendar. The email states the opening date and the deadline (`fechaLimiteVendedor`) of the fortnight (quincena) that opens that day. Sender is `noreply@litoprocess.com` via SMTP.

The only code today is the reference implementation in `references/envio-recordatorio/` (not a git repo; no tests, linter or build). Docs, comments, identifiers and email copy are in Spanish — keep it that way.

## Commands

Run from `references/envio-recordatorio/` (Python 3.10+, `pip install gspread`):

```
python enviar_recordatorio.py --fecha 2026-12-16 --simular            # no send; writes .eml files to vista_previa/
python enviar_recordatorio.py --fecha 2026-12-16 --prueba yo@dominio  # real send, every message to one inbox; not logged to registro
python enviar_recordatorio.py                                         # production run for today
```

`--config` points at an alternate ini. For offline testing set `[datos] fuente = csv` in `config.ini` and supply `prueba/Agentes.csv` and `prueba/Calendario.csv` (not present in the repo). Use `--simular` when verifying changes; a run without `--simular`/`--prueba` sends real email to every salesperson.

## Architecture (`enviar_recordatorio.py`)

Single-file pipeline in `main()`:

1. `leer_hojas` — loads two tables, *Agentes* and *Calendario*, either from Google Sheets (gspread service account, `cuenta_servicio.json`, sheet IDs in `config.ini`) or from local CSV. Every row passes through `normalizar`, which lowercases/strips header names, so all lookups use lowercase keys (`fechaaperturavendedor`, `estatus`, `año`/`anio`, …).
2. `quincena_que_abre` — finds the calendar row whose opening date equals the target date; if none, logs and exits 0. `parse_fecha` accepts several date formats.
3. `vendedores_alta` — filters `estatus == ALTA`, skips rows without a valid email (warning in log).
4. `armar_correo` — builds a multipart message (plain text + inline-styled table HTML). `ejemplo_correo.html` is a rendered sample of this HTML; keep the text and HTML parts in sync when editing copy. Dates are formatted in Spanish by hand (`DIAS`/`MESES`), not via locale.
5. Send loop — one SMTP connection (`conectar_smtp`: `ssl` / `starttls` / `ninguna`), reconnect-and-retry once on disconnect, `pausa_segundos` between messages.

Idempotency: `registro_envios.csv` (auto-created next to the script) is keyed by period `AAAA-MM-Qn`; reruns on the same day skip addresses already `ENVIADO` and retry `ERROR`s. `--prueba` neither reads nor writes successful entries. Logs go to `logs/recordatorio_AAAAMM.log`. Exit code is 1 if any send failed or the opening row has no valid deadline.

## Gotchas

- `qry_Recordatorio.sql` shows the SQL Server source of the same data (`calendarioCierres`, `v_listAgentesComisiones`). It is ISO-8859-1 with CRLF — don't re-save it as UTF-8 blindly. Its agent column is `nombreAgente`, while the script reads `nombre`; mapping is needed if the data source switches to SQL.
- `config.ini` holds live SMTP credentials. Don't echo them in output or copy them into other files.
