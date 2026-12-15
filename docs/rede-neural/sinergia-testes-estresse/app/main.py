"""Aplicação Flask — SinergIA - Testes de Estresse."""
import logging

from flask import Flask, jsonify, redirect, render_template, request, url_for

from .avaliacao import ErroValidacao, avaliar
from .questionario import (CODIFICADAS, COMPLEMENTARES, ESCALAS, FIXAS, ITENS, METADADOS, OBRIGATORIAS,
                           QUESTIONARIO, papel, pergunta_avaliacao)

# Logs só com eventos técnicos: nenhuma resposta, vetor ou resultado individual é registrado.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sinergia.estresse")


def create_app():
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

    contexto_comum = {"meta": METADADOS}

    @app.template_filter("br")
    def numero_br(valor, casas=2):
        """Formata número no padrão brasileiro (vírgula decimal)."""
        return f"{valor:.{casas}f}".replace(".", ",")

    @app.after_request
    def cabecalhos(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'")
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # ---------- páginas ----------
    @app.get("/")
    def avaliacao():
        return render_template("avaliacao.html", aba="avaliacao",
                               obrigatorias=[pergunta_avaliacao(v) for v in OBRIGATORIAS],
                               complementares=[pergunta_avaliacao(v) for v in COMPLEMENTARES],
                               fixas=FIXAS, itens=ITENS, codificadas=CODIFICADAS, **contexto_comum)

    @app.get("/sobre")
    def sobre():
        return render_template("sobre.html", aba="sobre", q=QUESTIONARIO, escalas=ESCALAS,
                               papel=papel, codificadas=CODIFICADAS, **contexto_comum)

    # endereços da versão anterior continuam funcionando
    @app.get("/avaliacao")
    def avaliacao_antiga():
        return redirect(url_for("avaliacao"), code=301)

    @app.get("/questionario")
    def questionario_antigo():
        return redirect(url_for("sobre") + "#dados-treinamento", code=301)

    # ---------- API ----------
    @app.post("/api/prever")
    def api_prever():
        dados = request.get_json(silent=True)
        if not isinstance(dados, dict):
            return jsonify({"erro": "Envie um JSON com o campo 'respostas'."}), 400
        respostas = dados.get("respostas")
        try:
            registro, avisos = avaliar(respostas, modo=dados.get("modo"), id_funcionario=dados.get("id_funcionario"))
        except ErroValidacao as e:
            log.info("avaliação recusada: %s", e.mensagem)
            return jsonify({"erro": e.mensagem, **e.detalhes}), 400
        log.info("avaliação concluída (modo=%s)", registro["tipo_avaliacao"])
        return jsonify({"avaliacao": registro, "avisos": avisos})

    @app.get("/api/questionario")
    def api_questionario():
        return jsonify({"escala": ESCALAS["concordancia5"],
                        "obrigatorias": [pergunta_avaliacao(v) for v in OBRIGATORIAS],
                        "complementares": [pergunta_avaliacao(v) for v in COMPLEMENTARES],
                        "fixas": FIXAS})

    @app.get("/api/modelo")
    def api_modelo():
        return jsonify(METADADOS)

    @app.get("/saude")
    def saude():
        return jsonify({"status": "ok", "versao_modelo": METADADOS["versao_modelo"]})

    @app.errorhandler(404)
    def nao_encontrado(_):
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Rota não encontrada."}), 404
        return render_template("404.html", aba=None, **contexto_comum), 404

    @app.errorhandler(413)
    def grande_demais(_):
        return jsonify({"erro": "Requisição grande demais."}), 413

    return app


app = create_app()
