const catalog = [
  {id: 'A72', location: 'South lobby'},
  {id: 'A27', location: 'North lobby'},
  {id: 'B12', location: 'Mail room'}
]
const collected = new Set(JSON.parse(localStorage.getItem('collected') || '["B12"]'))
const dialog = document.querySelector('dialog')
const list = document.querySelector('#parcels')

function snapshot() {
  return {parcels: catalog.map(item => ({...item, collected: collected.has(item.id)}))}
}

function render() {
  const {parcels} = snapshot()
  const count = parcels.filter(item => !item.collected).length
  document.querySelector('#status').textContent = count + ' waiting for pickup'
  list.replaceChildren()
  for (const item of parcels) {
    const row = document.createElement('article')
    const title = document.createElement('h2')
    title.textContent = 'Parcel ' + item.id
    const detail = document.createElement('p')
    detail.textContent = item.location
    const action = document.createElement(item.collected ? 'strong' : 'button')
    action.textContent = item.collected ? 'Collected' : 'Mark as collected'
    if (!item.collected) {
      action.setAttribute('aria-label', 'Mark parcel ' + item.id + ' as collected')
      action.onclick = () => {
        document.querySelector('#prompt').textContent = 'Collect parcel ' + item.id + '?'
        dialog.returnValue = 'cancel'
        dialog.onclose = () => {
          if (dialog.returnValue !== 'collect') return
          collected.add(item.id)
          localStorage.setItem('collected', JSON.stringify([...collected]))
          render()
        }
        dialog.showModal()
      }
    }
    row.append(title, detail, action)
    list.append(row)
  }
}

render()
window.MTB = {snapshot}
