# Atribución de los datos

Los ficheros de `data/contracts/` son contratos de la **Contract Understanding Atticus Dataset
(CUAD) v1**, de The Atticus Project, publicada con licencia Creative Commons Attribution 4.0
(CC BY 4.0).

- Web: https://www.atticusprojectai.org/cuad
- Repositorio: https://github.com/TheAtticusProject/cuad
- Artículo: Hendrycks, Burns, Chen y Ball, "CUAD: An Expert-Annotated NLP Dataset for Legal
  Contract Review", NeurIPS 2021, arXiv:2103.06268.

Los contratos son documentos públicos presentados ante la SEC (EDGAR). Los autores de CUAD no
hacen ninguna declaración sobre la situación de derechos de los contratos subyacentes.

Cambios respecto al original: se usa solo el texto completo de ocho contratos y se han
reenvuelto las líneas a 100 caracteres con `tools/prep_cuad.py`. El prefijo numérico de cada
fichero es el índice del contrato en `CUADv1.json`.

Las variantes con defectos plantados que genera este repo son obras derivadas hechas para
evaluar modelos. No son versiones auténticas de esos contratos y no deben circular como tales.

Los de `data/contracts-largos/`, `data/contracts-muy-largos/` y `data/contracts-extra-largos/`
vienen de los mismos datos, tomados de la carpeta
`full_contract_txt` de la copia de CUAD v1 en Hugging Face (`theatticusproject/cuad`). No llevan
índice porque no salen de `CUADv1.json`: el nombre del fichero resume el del original.
