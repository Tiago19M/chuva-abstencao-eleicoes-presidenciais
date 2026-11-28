Bases de dados necessárias:
1. TSE - Abstenção e comparecimento por município e turno das eleições presidenciais;
2. INPE/CPTEC - produto MERGE contendo a precipitação diária em grades de 10x10km.
3. IBGE - Censo demográfico de 2022, população e PIB dos municípios.

obs: a integração pode ser feita pelo código de município do IBGE, comum às bases

Formulamos as seguintes três perguntas:
1- A chuva no dia da eleição altera a abstenção municipal quando comparado o mesmo município em eleições distintas e com municípios distintos da mesma região?
2- O efeito da chuva depende do perfil do município (grau de urbanização, renda, escolaridade, ...)?
3- É possível identificar grupos de municípios com sensibilidade distinta à chuva? Quais características socioeconômicas os distinguem?




Ideias até o momento:
* A base do CPTEC vai fornecer informações do tempo local em grades de 10x10km, então, para determinar o tempo num local de votação, podemos utilizar um centróide no município e atribuir as informações da grade mais próxima a ele.

