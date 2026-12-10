-- #####################################
-- 1. dataset de entregas
-- #####################################
select
  e.ID
, a.nome as assistente
, co.nome as condutor
, if(cd.Modelo = 'Carryall 700 van box', 'van box', 'caçamba') as carrinho
, e.horario_requisicao
, e.inicio_conducao_coleta
, e.inicio_coleta
, e.fim_coleta
, e.fim_conducao_entrega
, e.fim_entrega
, s.status
, o.observacao
, lc.local as Local_coleta
, lc.lat as lat_coleta
, lc.long as long_coleta
, le.local as Local_entrega
, le.lat as lat_entrega
, le.long as long_entrega
, d.distancia_m
from entregas e
  join assistentes a           on a.ID = e.assistenteID
  join carrinhos c             on c.ID = e.carrinhoID
  join carrinhos_detalhes cd   on cd.ID = c.detalheID
  join condutores co           on co.ID = e.condutorID
  join locais lc               on lc.ID = e.coleta_localID
  join locais le               on le.ID = e.entrega_localID
  join distancias d            on (d.coleta_localID = e.coleta_localID and d.entrega_localID = e.entrega_localID)
  left join observacoes o      on o.ID = e.observacaoID
  join status s                on s.ID = e.statusID
;


-- #####################################
-- 2. dataset de itens entregues de cada pedido de entrega
-- #####################################
select 
  ie.ID
, ie.entregaID
, i.nome as item
, replace(substr(i.nome, instr(i.nome, '#')), '#', 'SKU-') as sku
, a.acervo
, c.categoria
, i.cubagem
from itens_entregas ie
join itens i on i.ID = ie.itemID
join categorias c on c.ID = i.categoriaID
join acervos a on a.ID = c.acervoID
;


-- #####################################
-- 3. dataset de itens cadastrados
-- #####################################
  select
  i.ID
, i.nome as item
, a.acervo
, c.categoria
from itens i
  left join categorias c on c.ID = i.categoriaID
  left join acervos a on a.ID = c.acervoID
;
