# DuelCode

Esolang experimental donde un programa es un conjunto de cartas, y ejecutar es
emitir eventos y resolver cadenas.

**Proyecto no oficial, sin relación con Konami.** Los nombres de carta son
referencia temática; la semántica es propia y está documentada carta por carta.

```
SUMMON dragon 3000
SUMMON mago 1500
SET MirrorForce ON ATTACK
ATTACK dragon mago
```

El mago sobrevive. No por ser fuerte: el atacante muere durante la cadena, y
cuando el ataque va a aplicarse ya no hay quien ataque.

---

## ¿Qué es DuelCode?

Una máquina **dirigida por eventos**. No tiene contador de programa.

Su hermano [PokéCode](https://github.com/DannyBaanks/Pokecode) es lo contrario:
una máquina de acumulador con 151 opcodes que se ejecutan en orden. Los dos
exploran la misma pregunta —¿puede un dominio familiar servir de puente hacia
conceptos computacionales?— desde extremos opuestos.

| | PokéCode | DuelCode |
|---|---|---|
| control | `PC` secuencial + saltos | eventos y cadenas |
| instrucción | un Pokémon = un opcode | una carta = un efecto |
| bucle | instrucción de salto | emerge de un ciclo de eventos |
| orden | posición en el programa | orden de puesta y prioridad |

No comparten runtime. No se tocan.

## Filosofía

```
dominio familiar → comportamiento → concepto computacional → sintaxis formal
```

Primero el comportamiento. La sintaxis después, y sólo si hace falta.

El recorrido que persigue el experimento es este, en tres momentos:

1. *«ah, esto funciona como una cadena de Yu-Gi-Oh!»*
2. *«ah, esto es un sistema dirigido por eventos»*
3. *«ah, esto es un bucle»*

**Nada de esto está demostrado pedagógicamente.** Es la hipótesis del
experimento, no su resultado. Ver *Limitaciones*.

## Modelo de máquina

```
fuente → parser → motor de eventos/cadena → checker de invariantes
                                                  ↓
                                            ALLOW / DENY
                                                  ↓
                                             resolución
```

Cuatro verbos, los mismos que el juego:

| Verbo | Forma | Qué hace |
|---|---|---|
| `SUMMON` | `SUMMON <etiqueta> <valor>` | celda con nombre en el campo |
| `ACTIVATE` | `ACTIVATE <Carta> [args]` | efecto inmediato |
| `SET` | `SET <Carta> ON <EVENTO> DO <Carta> [args]` | registra un manejador |
| `ATTACK` | `ATTACK <atacante> <objetivo>` | emite el evento `ATTACK` |

Un evento se escribe `TIPO` o `TIPO:arg`. Escuchar `ATTACK` es escuchar
cualquier ataque; `ATTACK:dragon`, sólo el de ese monstruo.

## Familias de cartas

La semántica la define el comportamiento, no el nombre.

| Familia | Qué es computacionalmente |
|---|---|
| `MONSTER` | celda con nombre y valor |
| `SPELL` | acción inmediata |
| `TRAP` | manejador de evento de un solo uso |
| `CONTINUOUS_TRAP` | manejador persistente — **de aquí salen los bucles** |
| `QUICK` | manejador prioritario: resuelve antes, sin importar el orden |
| `CONTINUOUS_SPELL` | modificador persistente |
| `FIELD` | modo global; cambia cómo resuelven los demás |

Quince cartas activables cubren las seis familias activables; `PotOfAvarice`
es una decimosexta carta `FORBIDDEN` para demostrar el checker. Con eso hay
memoria, condición, secuencia, bucle, entrada y salida; más cartas darían
vocabulario, no poder expresivo.

Las seis que Danny propuso conservan su idea pero no su texto oficial:
`PotOfGreed` lee entrada, `DarkHole` limpia el campo, `MonsterReborn` restaura
estado, `MysticalSpaceTyphoon` **desregistra un manejador vivo**,
`MirrorForce` reacciona a un ataque, `Polymerization` compone dos estados.

## Cadena

Lo más importante del lenguaje, y lo que lo separa de PokéCode:

```
ACTIVATE A
    → evento
    → la trampa B escuchaba: se encadena
    → la trampa C escuchaba: se encadena
    → resolución LIFO: C, luego B, luego A
```

**La última carta encadenada resuelve primero.** Es la regla real del juego, y
aquí es el único mecanismo de ordenación que existe: para que algo ocurra
antes, se pone después.

De ahí salen las tres cosas que hacen falta para computar, y ninguna es un
salto:

- **condición** — una trampa se dispara sólo si su evento ocurre;
- **secuencia** — el orden de puesta decide el orden de resolución;
- **bucle** — una trampa continua se re-arma y vuelve a dispararse.

Un evento emitido durante una resolución **espera** a que la cadena termine.
Sin esa regla, un efecto que responde a sí mismo agotaría la pila; con ella, el
ciclo se vuelve iteración y sigue siendo observable paso a paso.

## Estado

El mínimo que hace falta para computar:

```
monstruos    celdas con nombre y valor
contadores   memoria NO acotada (enteros de Python)
campo        cartas boca arriba y trampas boca abajo = manejadores vivos
cementerio   historia; permite restaurar estado anterior
cadena       pila LIFO de resoluciones pendientes
pendientes   cola de eventos
traza        cada paso, registrado
```

`traza` no es depuración. La Escuela necesita comportamiento **observable**:
una afirmación sobre lo que hizo el programa tiene que poder comprobarse contra
el registro, no narrarse.

## Invariantes (la banlist como capa de reglas)

La banlist inspiró una capa propia. **La banlist oficial es sólo referencia
temática**: estas son reglas de este lenguaje, no reglas del juego, y ninguna
pretende ser un teorema.

Lo que esta capa enseña:

> Una carta puede ser **sintácticamente válida** y aun así ser **ilegal en este
> estado**.

En computación eso es la diferencia entre semántica estática y dinámica. Aquí
se descubre chocando contra ella.

| Estado | Cardinalidad |
|---|---|
| `FORBIDDEN` | nunca |
| `LIMITED` | una vez |
| `SEMI_LIMITED` | dos veces |
| `UNLIMITED` | libre |

| Invariante | Regla |
|---|---|
| `INV-001` | nadie se activa más veces de las que su estado permite |
| `INV-002` | una carta no se encadena dos veces en la misma cadena; puede rearmarse para eventos posteriores en la cola |
| `INV-003` | una cadena no supera 64 eslabones |
| `INV-004` | un efecto no apunta a algo que no está en el campo |
| `INV-005` | una carta `FORBIDDEN` nunca se activa |
| `INV-006` | no hay dos cartas de campo activas a la vez |

Códigos de error: `STATE_INVARIANT_VIOLATION`, `CHAIN_VIOLATION`,
`ILLEGAL_TARGET`, `ILLEGAL_EFFECT`, `RESOLUTION_CONFLICT`.

```
$ py parser.py examples/ilegal.duel
[ILLEGAL_TARGET] INV-004: Polymerization necesita a y b en el campo
```

Esa misma línea es legal si `a` y `b` están invocados. El programa no cambió:
cambió el estado.

## Ejecución

```bash
# Motor público (también acepta parser.py)
python host.py corpus/006_Ascension.duel
python host.py examples/cuenta_atras.duel
python host.py --list
# Lista las 16 cartas
python parser.py examples/cadena.duel        # compatible
```

### Corpus canónico `corpus/` — 1 carta → 1 ejemplo visible

`corpus/` = **canonical card examples**. Cada archivo:

- corresponde a **exactamente una carta**;
- muestra la **forma mínima válida** de usarla;
- sirve como **referencia para humanos y LLMs**;
- puede **ejecutarse directamente** con el host (`python host.py corpus/006_Ascension.duel`);
- **NO sustituye** los tests semánticos.

> $$ \boxed{ \text{1 carta} \rightarrow \text{1 ejemplo canónico visible} } $$

Para cartas complejas el ejemplo es una *flashcard ejecutable* con contexto:

```duel
# PRE: contador x=0
# POST: x=1
ACTIVATE MagicalCitadel x
ACTIVATE Ascension x
```

```duel
# demonstrate Vigilance loop — cuenta atrás 2..0
SET Vigilance ON SIGNAL:loop DO Descent a
SET Vigilance ON COUNTER_DROP:a DO Proclamation loop
ACTIVATE Proclamation loop
```

Separación limpia:

| Carpeta/archivo | Rol |
|---|---|
| `corpus/` | **cómo se usa** |
| `tests/` | **cómo sabemos que funciona** |
| `README` | **qué significa** |
| `host.py` + `parser.py` + `duelcode.py` | **cómo se ejecuta** |

Con 16 cartas, esto evita que el siguiente humano o LLM tenga que adivinar la forma correcta.

### Ejemplos integrados

```
python parser.py examples/cadena.duel        # resolución y contexto
python parser.py examples/cuenta_atras.duel  # bucle sin salto → 2, 1, 0
python parser.py examples/prioridad.duel     # QUICK se salta el orden
python parser.py examples/ilegal.duel        # válido pero ilegal
# Corpus por carta
python host.py corpus/010_MirrorForce.duel
for f in corpus/*.duel; do python host.py "$f" > /dev/null && echo "$f OK"; done
```

## TESTURINGS

`testurings.py` **no** es un ejemplo hecho a mano: es un traductor mecánico de
programas de máquina de contadores a DuelCode.

```
INC(r, j)        Vigilance ON SIGNAL:i DO Proclamation j    (puesta 1.ª)
                 Vigilance ON SIGNAL:i DO Ascension r       (puesta 2.ª)

JZDEC(r, j, k)   Vigilance ON SIGNAL:i DO Descent r <tag>
                 Vigilance ON COUNTER_DROP:<tag>  DO Proclamation j
                 Vigilance ON COUNTER_EMPTY:<tag> DO Proclamation k
```

Resultados medidos:

```
suma(2,3)       → [5]    (23 pasos)
suma(7,5)       → [12]   (38 pasos)
multiplica(3,4) → [12]   (153 pasos)
multiplica(6,7) → [42]   (477 pasos)
```

**Lo que esto demuestra:** DuelCode expresa cualquier programa de máquina de
contadores, porque existe la función que lo traduce.

**Lo que NO demuestra:** que DuelCode sea universal sin más. Las máquinas de
contadores con dos registros son Turing-completas bajo una codificación de la
entrada (Minsky, 1967); con tres o más la construcción es directa. La
afirmación hereda esas condiciones exactas, ni una más.

`suma` es una máquina de **dos contadores estricta** (`a`, `b`), que es la
hipótesis literal de Minsky. `multiplica` usa cuatro por comodidad, no por
necesidad.

### Por qué no hay reducción desde Brainfuck

Los lenguajes hermanos (SpellCode, DotaCode, PokéCode) demuestran universalidad
traduciendo Brainfuck. DuelCode **no puede**, y conviene decir por qué en vez de
omitirlo:

Brainfuck necesita una cinta con puntero móvil. En DuelCode cada acceso a un
contador usa un nombre **literal**, tomado de los argumentos de la carta y fijo
en el momento de escribir el programa:

```python
nombre = str(carta.args[0])
duel.contadores[nombre] = ...
```

No hay direccionamiento indirecto: ninguna carta puede leer un contador cuyo
nombre se calcule en ejecución. Sin eso, `>` y `<` de Brainfuck no tienen
traducción. La reducción por máquina de contadores es la que corresponde a
esta arquitectura, y es la que está.

## Tests

```
py -m unittest discover -s tests
python gen_16_duel.py  # verifica 16 .duel canónicos (15 PASS + 1 FORBIDDEN) con POST
```

49 pruebas cubren cartas, efectos, eventos, cadena, resolución, memoria, E/S, errores,
invariantes, traza, y los programas traducidos. El corpus `corpus/` añade 16 ejemplos
con **POST auto-verificado** (`gen_16_duel.py` comprueba `contadores/monstruos/salida` contra `# POST:`; no solo “no lanzó”) que no sustituyen los tests, solo guían el uso.

### Ejemplos funcionales (no maqueta)

Dos programas en `examples/` demuestran cómputo no trivial sin hardcodeo
(la misma idea que en PokéCode/SpellCode/DotaCode, cada uno en su dominio):

| Ejemplo | Archivo | Qué prueba | Salida |
|---------|---------|------------|--------|
| **Fibonacci 10** | `examples/fibonacci.duel` | `MagicalCitadel`/`Ascension`/`Descent`, `Vigilance` (bucle), `Revelation` (salida), cadena LIFO y `COUNTER_DROP/EMPTY` | `0,1,1,2,3,5,8,13,21,34` en `salida` |
| **FizzBuzz 1..15** | `examples/fizzbuzz.duel` | `MagicalCitadel`+`Revelation` tabla 1..15 (101/102/103 proxy) | `1,2,101...` |
| **FizzBuzz CORE 1..15** | `examples/fizzbuzz_core.duel` | `Descent` loops para `r=i%3`/`r=i%5` con `Vigilance`, `Revelation` | `1,2,Fizz...` (MOD puro, en progreso) |

```bash
python host.py examples/fibonacci.duel
# -> salida: [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]  (7072 pasos)
python host.py examples/fizzbuzz.duel
# -> salida: [1,2,101,4,102,101,7,8,101,102,11,101,13,14,103] (101=Fizz,102=Buzz,103=FizzBuzz)

# Fibonacci usa la misma máquina de contadores que testurings.py:
# OUT a -> CLR_C -> COPY_A (a->c,tmp) -> REST_A -> COPY_B (b->c,tmp) -> REST_B
# -> CLR_A -> COPY_B_TO_A (b->a) -> CLR_B -> COPY_C_TO_B (c->b) -> DEC_N -> LOOP/HALT
# Python solo ensambla Vigilance; la computación la hace el motor de eventos.
```

> **Nota:** igual que `suma`/`multiplica` de `testurings.py`, `fibonacci.duel` es una
> máquina de contadores compilada a `Vigilance`. No hay `if` Python en el bucle.

## Limitaciones

Conocidas y sin resolver:

- **Nada está probado pedagógicamente.** La tesis del puente
  comportamiento→concepto es la hipótesis del experimento. Sin datos.
- **El evento de decremento es global.** `Descent` acepta una etiqueta opcional
  justo por eso; sin ella, dos sitios que decrementen el mismo contador
  comparten rama. Se descubrió construyendo la multiplicación, no diseñando.
- **No hay recursión ni subrutinas.** Las señales son globales: no hay pila de
  llamadas ni ámbitos.
- **`MAX_PASOS` corta los bucles infinitos.** El tope duro es `100_000` pasos;
  un `max_pasos` mayor se limita a ese valor. Cortar no es terminar, y el
  estado lo declara (`cortado_por_limite`).
- **Sin comprobación estática.** Todo se descubre en ejecución.
- **Quince cartas activables y una `FORBIDDEN`.** No es Master Duel y no pretende serlo.

## Estado experimental

Esto es un experimento de ISyCo, no un producto.

- Lo que corre, corre y está medido arriba.
- Lo que se afirma sobre computabilidad lleva su condición escrita.
- Lo que se espera del lado pedagógico está marcado como hipótesis.

Antes de cualquier publicación amplia queda pendiente revisar el uso de nombres
de carta como referencia temática. Aquí no se hace ninguna afirmación legal.

> Behavior before syntax. Evidence before narrative. Never guess.
