-- Teléfono del contacto cuando Meta lo manda junto a la BSUID. Se responde a él porque los números de
-- prueba de Meta solo aceptan destinatarios de su lista, que es por teléfono, no por BSUID.
alter table contacts add column telefono text;
