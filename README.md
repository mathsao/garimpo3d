# Garimpo3D (uso pessoal)

Garimpa produtos impressos em 3D, compara preços na **Shopee**, no **TikTok Shop** e no **Mercado Livre**, calcula seu lucro real e cria e publica anúncios com IA. Os links de modelos do **MakerWorld** aparecem junto, com a licença de cada um.

Tudo roda no GitHub, sem pesar o seu computador:

| Parte | Onde roda | O que faz |
|---|---|---|
| **Garimpar** | GitHub Actions, 3× por dia (8h, 14h e 20h) | coleta anúncios, vendas e preços e calcula nota, concorrência e lucro |
| **Painel** | GitHub Pages (pasta `docs/`) | nichos, mais vendidos, modelos do MakerWorld, calculadora e fila de anúncios |
| **Gerar anúncios** | Actions (você clica em *Run*) | a OpenAI escreve 3 títulos e a descrição e gera 3 imagens |
| **Publicar** | Actions (você aprova no painel) | publica pelas APIs oficiais das três plataformas |

> Os dados que aparecem agora são **de exemplo**. Eles somem no primeiro garimpo com as suas chaves.

---

## 1. Ajuste seus custos

Edite o `config.yaml`: preço do filamento, consumo da impressora, energia, embalagem, imposto, margem desejada e os **termos de busca**. O peso e o tempo de cada peça ficam em `peca_padrao` e `pecas`.

## 2. Cadastre as chaves (segredos)

Em **Settings → Secrets and variables → Actions → New repository secret**. Nunca coloque chaves no código nem no chat.

| Segredo | Para quê | Onde conseguir |
|---|---|---|
| `OPENAI_API_KEY` | textos e imagens | platform.openai.com → API keys |
| `SHOPEE_AFILIADO_APP_ID`, `SHOPEE_AFILIADO_SECRET` | **garimpo** na Shopee (vendas, preços) | affiliate.shopee.com.br → Open API |
| `SHOPEE_PARTNER_ID`, `SHOPEE_PARTNER_KEY`, `SHOPEE_SHOP_ID`, `SHOPEE_REFRESH_TOKEN` | **publicar** na Shopee | open.shopee.com → criar app → autorizar a loja |
| `ML_CLIENT_ID`, `ML_CLIENT_SECRET`, `ML_REFRESH_TOKEN` | garimpo **e** publicação no Mercado Livre | developers.mercadolivre.com.br → criar aplicação → autorizar |
| `TIKTOK_APP_KEY`, `TIKTOK_APP_SECRET`, `TIKTOK_REFRESH_TOKEN`, `TIKTOK_SHOP_CIPHER` | publicar no TikTok Shop | partner.tiktokshop.com → criar app → autorizar a loja |
| `GH_PAT` | o robô atualiza sozinho os tokens que mudam a cada renovação (Shopee, ML e TikTok) | github.com/settings/tokens → *fine-grained*, só este repositório, permissão **Secrets: read and write** |

Dá para começar só com `OPENAI_API_KEY` e o Mercado Livre. Cada plataforma sem chave é pulada.

Na Shopee, preencha também `publicacao.shopee_canal_logistico_id` no `config.yaml`. É o ID do seu canal de envio, que aparece no retorno de `logistics/get_channel_list`.

## 3. Ligue o painel

**Settings → Pages → Branch `main`, pasta `/docs` → Save.** O endereço fica `https://mathsao.github.io/garimpo3d/`.

> No plano gratuito do GitHub, o Pages só funciona com repositório **público**. Os segredos continuam protegidos, mas os dados do painel (preços e custos) ficam visíveis para quem tiver o link. Para manter tudo privado, rode o painel no seu computador: `cd docs && python -m http.server` e abra `http://localhost:8000`.

## 4. Uso no dia a dia

1. O **Garimpar** roda sozinho. Para rodar na hora: aba *Actions → Garimpar → Run workflow*.
2. Abra o painel e veja os nichos com as maiores notas.
3. *Actions → Gerar anúncios → Run workflow* cria rascunhos dos 3 melhores nichos, ou dos termos que você digitar.
4. No painel, aba **Anúncios**, revise o texto, as imagens e os preços e clique em **Aprovar e publicar**. O ID é copiado e a página do workflow abre: cole o ID e clique em *Run workflow*.

Quando você confiar nos resultados, `publicacao.exige_aprovacao: false` faz o **Gerar** publicar direto, sem aprovação.

## Como a nota do nicho é calculada (0 a 10)

- **Procura (35%)**: vendas somadas dos anúncios encontrados.
- **Margem (30%)**: seu lucro vendendo no **preço mediano** do mercado.
- **Concorrência (20%)**: quanto as 3 maiores lojas concentram das vendas. *Aberto* fica abaixo de 45%, *disputado* até 70% e *dominado* acima disso.
- **Espaço (15%)**: quantos anúncios têm pelo menos uma venda.

## Limites conhecidos

- **TikTok Shop**: a API de vendedor não busca produtos de outras lojas. Ele entra no preço e na publicação, mas não no garimpo.
- **MakerWorld**: não tem API oficial. O robô lê a página de busca e, se o site bloquear o GitHub, só os links ficam de fora. A coluna de licença indica *permite venda*, *não permite venda* (NC ou Standard) ou *conferir*.
- **Vendas no Mercado Livre**: a API nem sempre informa as vendas de cada anúncio. Nesse caso, a nota usa a Shopee.
- **Publicação**: categorias e atributos obrigatórios variam por produto. Se uma plataforma recusar o anúncio, o motivo aparece no painel.
- **Imagens geradas por IA** são ilustrações. Para evitar reclamação de "diferente da foto", troque por fotos reais da peça assim que possível.
- **Taxas** (conferidas em dez/2026): Shopee 20% + R$ 4,50 até R$ 79,99; TikTok 10% + R$ 4 abaixo de R$ 50, mais 6% do Programa de Frete; ML Clássico 12% + custo fixo abaixo de R$ 79. Confira sempre na Central do Vendedor e ajuste no `config.yaml`.

## Rodar localmente (opcional)

```bash
pip install -r requirements.txt
python -m garimpo.cli demo        # dados de exemplo
python -m garimpo.cli garimpar    # dados reais (exporte os segredos como variáveis de ambiente)
python -m pytest -q tests
```
