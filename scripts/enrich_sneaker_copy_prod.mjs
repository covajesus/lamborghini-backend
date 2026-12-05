/**
 * Enrich product titles + long Spanish descriptions (Lamborghini lifestyle tone).
 * PATCH https://api.lamborghinichile.cl/api/v1/products/:id
 */
const API = 'https://api.lamborghinichile.cl/api/v1'
const EMAIL = 'admin@example.com'
const PASSWORD = 'Admin123!'

/** @type {Record<string, { name: string, accent: string, materials: string }>} */
const COPY = {
  'sn-wa-04': {
    name: 'Zapatillas Automobili Lamborghini en Cuero Beige Taupe',
    accent: 'beige taupe con contraste suave',
    materials: 'cuero y gamuza en tonos arena',
  },
  'sn-wa-09': {
    name: 'Zapatillas Automobili Lamborghini Blancas Cemento',
    accent: 'blanco cemento con detalles sobrios',
    materials: 'cuero blanco y acabados en gris claro',
  },
  'sn-wa-10': {
    name: 'Zapatillas Automobili Lamborghini Blancas con Escudo',
    accent: 'blanco limpio con el escudo en primer plano',
    materials: 'cuero premium y logo lateral oficial',
  },
  'sn-wa-08': {
    name: 'Zapatillas Automobili Lamborghini Blancas y Gris',
    accent: 'blanco y gris en equilibrio contemporáneo',
    materials: 'cuero bicromático y paneles técnicos',
  },
  'sn-wa-05': {
    name: 'Zapatillas Automobili Lamborghini Blancas Italia',
    accent: 'blanco con acento Italia en la silueta',
    materials: 'cuero blanco y detalles de inspiración italiana',
  },
  'sn-wa-24': {
    name: 'Zapatillas Automobili Lamborghini Blancas Navy',
    accent: 'blanco y navy de contraste nítido',
    materials: 'cuero blanco con paneles azul marino',
  },
  'sn-wa-22': {
    name: 'Zapatillas Automobili Lamborghini Carbón con Escudo',
    accent: 'carbón profundo con escudo en relieve visual',
    materials: 'cuero carbón y detalles oscuros de alto contraste',
  },
  'sn-wa-14': {
    name: 'Zapatillas Automobili Lamborghini Crema Mocha',
    accent: 'crema y mocha de calidez lifestyle',
    materials: 'cuero crema con gamuza mocha',
  },
  'sn-wa-23': {
    name: 'Zapatillas Automobili Lamborghini Crema Navy',
    accent: 'crema y navy de corte elegante',
    materials: 'cuero crema con acentos navy',
  },
  'sn-wa-01': {
    name: 'Zapatillas Automobili Lamborghini Escudo Navy',
    accent: 'navy con el escudo como firma de la casa',
    materials: 'cuero navy y marca lateral Automobili Lamborghini',
  },
  'sn-wa-12': {
    name: 'Zapatillas Automobili Lamborghini Gris Azul',
    accent: 'gris y azul en lectura urbana',
    materials: 'cuero gris con paneles azulados',
  },
  'sn-wa-02': {
    name: 'Zapatillas Automobili Lamborghini Gris Carbón',
    accent: 'gris carbón de presencia discreta',
    materials: 'cuero y texturas en escala de grises',
  },
  'sn-wa-06': {
    name: 'Zapatillas Automobili Lamborghini Gris Italia',
    accent: 'gris con acento Italia en el diseño',
    materials: 'cuero gris y detalles de inspiración italiana',
  },
  'sn-wa-20': {
    name: 'Zapatillas Automobili Lamborghini Heritage Tan',
    accent: 'tan heritage con carácter de colección',
    materials: 'cuero tan y acabados cálidos',
  },
  'sn-wa-11': {
    name: 'Zapatillas Automobili Lamborghini Mocha Crema',
    accent: 'mocha y crema de contraste suave',
    materials: 'gamuza mocha con cuero crema',
  },
  'sn-wa-03': {
    name: 'Zapatillas Automobili Lamborghini Navy Crema',
    accent: 'navy y crema de silueta limpia',
    materials: 'cuero navy con contraste crema',
  },
  'sn-wa-21': {
    name: 'Zapatillas Automobili Lamborghini Negras Carbón',
    accent: 'negro carbón total look',
    materials: 'cuero negro y texturas carbón',
  },
  'sn-wa-18': {
    name: 'Zapatillas Automobili Lamborghini Negras Plata',
    accent: 'negro con destellos plata',
    materials: 'cuero negro y acentos metalizados',
  },
  'sn-wa-07': {
    name: 'Zapatillas Automobili Lamborghini Negras Roja',
    accent: 'negro con acento rojo de energía',
    materials: 'cuero negro y detalle rojo signature',
  },
  'sn-wa-17': {
    name: 'Zapatillas Automobili Lamborghini Oliva Suela',
    accent: 'oliva con suela en tono tierra',
    materials: 'cuero oliva y suela contrastada',
  },
  'sn-wa-16': {
    name: 'Zapatillas Automobili Lamborghini Oliva Tan',
    accent: 'oliva y tan de inspiración outdoor',
    materials: 'cuero oliva con paneles tan',
  },
  'sn-wa-15': {
    name: 'Zapatillas Automobili Lamborghini Suela Escudo',
    accent: 'suela marcada y escudo Automobili Lamborghini',
    materials: 'cuero lifestyle con suela de goma y logo oficial',
  },
  'sn-wa-19': {
    name: 'Zapatillas Automobili Lamborghini Tan Oliva',
    accent: 'tan y oliva en armonía natural',
    materials: 'cuero tan con acentos oliva',
  },
  'sn-wa-13': {
    name: 'Zapatillas Automobili Lamborghini Tierra Suela',
    accent: 'tierra con suela en continuidad cromática',
    materials: 'cuero en tono tierra y suela a tono',
  },
}

/**
 * @param {{ name: string, accent: string, materials: string }} item
 * @returns {string}
 */
function buildDescription(item) {
  return [
    `Zapatillas lifestyle Automobili Lamborghini en acabado ${item.accent}. Corte en ${item.materials}, con el escudo de la casa, costuras precisas y suela de goma pensada para el día a día.`,
    `Una síntesis de diseño italiano y espíritu de pista: la misma pasión de Sant’Agata Bolognese, ahora en la calle. Pieza de Lamborghini Colección Chile, disponible en tallas EU 39 a 44.`,
    `Ideal para completar un look Lamborghini con presencia, confort y acabados de calidad. Compra online con envíos a todo Chile.`,
  ].join('\n\n')
}

async function login() {
  const res = await fetch(`${API}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: EMAIL, password: PASSWORD }),
  })
  const data = await res.json()
  const token = data.access_token || data.token
  if (!res.ok || !token) throw new Error(`login failed: ${JSON.stringify(data)}`)
  return token
}

/**
 * @param {string} token
 * @param {string} id
 * @param {{ name: string, description: string }} body
 */
async function patchProduct(token, id, body) {
  const res = await fetch(`${API}/products/${id}`, {
    method: 'PATCH',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  })
  const text = await res.text()
  if (!res.ok) throw new Error(`PATCH ${id} ${res.status}: ${text}`)
  return text ? JSON.parse(text) : null
}

async function main() {
  const token = await login()
  const ids = Object.keys(COPY)
  for (const id of ids) {
    const item = COPY[id]
    const description = buildDescription(item)
    await patchProduct(token, id, { name: item.name, description })
    console.log('OK', id, item.name)
  }
  console.log(`Updated ${ids.length} products`)
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
