SELECT
    dados.ano as ano,
    dados.id_municipio AS id_municipio,
    diretorio_id_municipio.nome AS id_municipio_nome,
    dados.sigla_uf AS sigla_uf,
    diretorio_sigla_uf.nome AS sigla_uf_nome,
    dados.populacao_urbana as populacao_urbana,
    dados.populacao_urbana_atendida_agua as populacao_urbana_atendida_agua,
    dados.populacao_urbana_atendida_esgoto as populacao_urbana_atendida_esgoto,
    dados.extensao_rede_agua as extensao_rede_agua,
    dados.extensao_rede_esgoto as extensao_rede_esgoto,
    dados.quantidade_ligacao_ativa_agua as quantidade_ligacao_ativa_agua,
    dados.quantidade_ligacao_ativa_esgoto as quantidade_ligacao_ativa_esgoto,
    dados.quantidade_ligacao_micromedia_ativa_agua as quantidade_ligacao_micromedia_ativa_agua,
    dados.volume_agua_produzido as volume_agua_produzido,
    dados.volume_agua_tratada_eta as volume_agua_tratada_eta,
    dados.volume_agua_consumido as volume_agua_consumido,
    dados.volume_agua_faturado as volume_agua_faturado,
    dados.volume_esgoto_coletado as volume_esgoto_coletado,
    dados.volume_esgoto_tratado as volume_esgoto_tratado,
    dados.volume_esgoto_faturado as volume_esgoto_faturado,
    dados.indice_hidrometracao as indice_hidrometracao,
    dados.indice_perda_distribuicao_agua as indice_perda_distribuicao_agua,
    dados.receita_operacional_direta as receita_operacional_direta,
    dados.despesa_exploracao as despesa_exploracao,
    dados.despesa_total_servico as despesa_total_servico,
    dados.investimento_total_prestador as investimento_total_prestador
FROM
    `basedosdados.br_mdr_snis.municipio_agua_esgoto` AS dados
    LEFT JOIN (
        SELECT DISTINCT
            id_municipio,
            nome
        FROM
            `basedosdados.br_bd_diretorios_brasil.municipio`
    ) AS diretorio_id_municipio ON dados.id_municipio = diretorio_id_municipio.id_municipio
    LEFT JOIN (
        SELECT DISTINCT
            sigla,
            nome
        FROM
            `basedosdados.br_bd_diretorios_brasil.uf`
    ) AS diretorio_sigla_uf ON dados.sigla_uf = diretorio_sigla_uf.sigla