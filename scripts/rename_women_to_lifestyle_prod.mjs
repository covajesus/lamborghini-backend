const API = 'https://api.lamborghinichile.cl/api/v1'
const EMAIL = 'admin@example.com'
const PASSWORD = 'Admin123!'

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

async function main() {
  const token = await login()
  const headers = {
    Authorization: `Bearer ${token}`,
    'Content-Type': 'application/json',
  }

  const listRes = await fetch(`${API}/categories?include_inactive=true`, { headers })
  const categories = await listRes.json()
  const women = categories.find((item) => item.id === 'cat-women' || item.slug === 'women')
  if (!women) {
    console.log('No women category found; current:', categories.map((c) => `${c.id}:${c.slug}`))
    return
  }

  const res = await fetch(`${API}/categories/${women.id}`, {
    method: 'PATCH',
    headers,
    body: JSON.stringify({
      slug: 'lifestyle',
      name: 'Lifestyle',
      line: 'Calzado y piezas del universo Automobili Lamborghini para el día a día.',
      image: '/media/products/prod-sneaker-navy.jpg',
      sort_order: 2,
      active: true,
    }),
  })
  const text = await res.text()
  if (!res.ok) throw new Error(`PATCH failed ${res.status}: ${text}`)
  console.log('Updated category to Lifestyle:', text)
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
