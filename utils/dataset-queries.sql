-- #####################################
-- 1. dataset de entregas
-- #####################################
select
  e.ID
, a.nome as assistente
, co.nome as condutor
, cd.Modelo as carrinho
, e.horario_requisicao
, e.inicio_conducao_coleta
, e.inicio_coleta
, e.fim_coleta
, e.fim_conducao_entrega
, e.fim_entrega
, s.status
, o.observacao
from entregas e
  left join assistentes a on a.ID = e.assistenteID
  left join carrinhos c on c.ID = e.carrinhoID
  left join carrinhos_detalhes cd on cd.ID = c.detalheID
  left join condutores co on co.ID = e.condutorID
  left join locais lc on lc.ID = e.coleta_localID
  left join locais le on le.ID = e.entrega_localID
  left join observacoes o on o.ID = e.observacaoID
  left join status s on s.ID = e.statusID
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
select categoria, count(*) from (
  select
  i.ID
, i.nome as item
, a.acervo
, c.categoria
from itens i
  left join categorias c on c.ID = i.categoriaID
  left join acervos a on a.ID = c.acervoID
) as a group by 1
;









-- ################################################################################

-- status de entregas
select 
  status
, count(*) as subtotal
, sum(count(*)) over() total
from entregas join status on statusID = status.ID
group by 1 order by 2 desc;

-- total de itens cadastrados por categoria
select 
  a.acervo
, c.categoria
, count(*) as total
from itens i
  left join categorias c on c.ID = i.categoriaID
  left join acervos a on a.ID = c.acervoID
group by 1, 2 order by 1,2;


-- total de entregas concluídas por categoria dos itens
select
  a.acervo
, c.categoria
, count(*) as concluidas 
from itens_entregas ie
  left join itens i on i.ID = ie.itemID
  left join categorias c on c.ID = i.categoriaID
  left join acervos a on a.ID = c.acervoID
  left join entregas e on e.ID = ie.entregaID
where e.statusID = 1 -- 'Concluída'
group by 1, 2 order by 3 desc;


