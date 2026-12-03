-- Traspaso a humano: en modo 'humano' la IA calla y un operador responde desde el dashboard.
alter table contacts add column modo text not null default 'bot' check (modo in ('bot', 'humano'));

-- Los mensajes del operador se distinguen de los de la IA en el historial.
alter table messages drop constraint messages_role_check;
alter table messages add constraint messages_role_check check (role in ('user', 'assistant', 'operador'));
