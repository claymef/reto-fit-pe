import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { BarcodeFoodModal } from './BarcodeFoodModal'

const scannerMocks = vi.hoisted(() => ({
  instances: [],
  start: vi.fn(),
  stop: vi.fn(),
  clear: vi.fn(),
  scanFile: vi.fn(),
}))

vi.mock('html5-qrcode', () => ({
  Html5QrcodeSupportedFormats: {
    EAN_13: 1,
    EAN_8: 2,
    UPC_A: 3,
    UPC_E: 4,
  },
  Html5Qrcode: class {
    constructor(elementId, config) {
      this.elementId = elementId
      this.config = config
      this.isScanning = false
      scannerMocks.instances.push(this)
    }

    start(...args) {
      this.isScanning = true
      return scannerMocks.start(...args)
    }

    stop() {
      this.isScanning = false
      return scannerMocks.stop()
    }

    clear() {
      return scannerMocks.clear()
    }

    scanFile(...args) {
      return scannerMocks.scanFile(...args)
    }
  },
}))

vi.mock('../../api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}))

const packagedFood = {
  id: 31,
  code: 'CUSTOM-31',
  barcode: '7501234567890',
  name: 'Bebida de prueba',
  brand: 'Marca',
  source_type: 'OPEN_FOOD_FACTS',
  calories_kcal: 42,
  protein_g: 1.2,
  fat_g: 0.5,
  carbs_g: 8.4,
  sugars_g: 7.8,
  fiber_g: 0.3,
  sodium_mg: 40,
  default_portion_grams: 250,
  default_portion_label: '1 vaso (250 ml)',
  can_edit: true,
}
const externalFood = { ...packagedFood, id: null, code: null, can_edit: false }

function mockOwnProducts() {
  api.get.mockImplementation((url) => {
    if (url === '/nutrition/foods') {
      return Promise.resolve({ data: { results: [packagedFood], count: 1 } })
    }
    return Promise.resolve({
      data: { status: 'found_external', barcode: packagedFood.barcode, food: externalFood },
    })
  })
}

describe('BarcodeFoodModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    scannerMocks.instances = []
    scannerMocks.start.mockResolvedValue(null)
    scannerMocks.stop.mockResolvedValue(null)
    scannerMocks.clear.mockReturnValue(undefined)
    scannerMocks.scanFile.mockResolvedValue(packagedFood.barcode)
    window.confirm = vi.fn(() => true)
    mockOwnProducts()
  })

  it('prefills an Open Food Facts result and saves it before registering the meal', async () => {
    const onRegisterFoodNow = vi.fn().mockResolvedValue(undefined)
    api.post.mockResolvedValue({ data: packagedFood })
    render(
      <BarcodeFoodModal
        onAddFood={vi.fn()}
        onRegisterFoodNow={onRegisterFoodNow}
      />,
    )

    fireEvent.change(screen.getByLabelText('Código de barras'), {
      target: { value: packagedFood.barcode },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Buscar' }))
    expect(await screen.findByText(/Encontrado en Open Food Facts/)).toBeInTheDocument()
    expect(screen.getByLabelText('Producto')).toHaveValue('Bebida de prueba')
    fireEvent.click(screen.getByRole('button', { name: 'Guardar y registrar ahora' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith(
      '/nutrition/foods/custom',
      expect.objectContaining({
        name: 'Bebida de prueba',
        barcode: packagedFood.barcode,
        source_type: 'OPEN_FOOD_FACTS',
        input_mode: 'per_100g',
        calories_kcal: 42,
      }),
    ))
    await waitFor(() => expect(onRegisterFoodNow).toHaveBeenCalledWith(packagedFood, 250))
  })

  it('registers a locally found product using a half portion', async () => {
    api.get.mockImplementation((url) => {
      if (url === '/nutrition/foods') {
        return Promise.resolve({ data: { results: [packagedFood], count: 1 } })
      }
      return Promise.resolve({
        data: {
          status: 'found_local',
          barcode: packagedFood.barcode,
          food: packagedFood,
        },
      })
    })
    const onRegisterFoodNow = vi.fn().mockResolvedValue(undefined)
    render(
      <BarcodeFoodModal
        onAddFood={vi.fn()}
        onRegisterFoodNow={onRegisterFoodNow}
      />,
    )
    fireEvent.change(screen.getByLabelText('Código de barras'), {
      target: { value: packagedFood.barcode },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Buscar' }))

    fireEvent.change(await screen.findByLabelText('Porción de Bebida de prueba'), {
      target: { value: 'half' },
    })
    expect(screen.getByLabelText('Cantidad en g/ml')).toHaveValue(125)
    fireEvent.click(screen.getByRole('button', { name: 'Registrar comida ahora' }))

    await waitFor(() => expect(onRegisterFoodNow).toHaveBeenCalledWith(packagedFood, 125))
  })

  it('scans an uploaded barcode photo and releases scanner resources', async () => {
    const onAddFood = vi.fn()
    const { unmount } = render(
      <BarcodeFoodModal onAddFood={onAddFood} onRegisterFoodNow={vi.fn()} />,
    )
    const photo = new File(['barcode-image'], 'barcode.png', { type: 'image/png' })
    fireEvent.change(screen.getByLabelText('Subir foto del código de barras'), {
      target: { files: [photo] },
    })

    expect(await screen.findByText(/Encontrado en Open Food Facts/)).toBeInTheDocument()
    expect(scannerMocks.scanFile).toHaveBeenCalledWith(photo, true)
    expect(scannerMocks.clear).toHaveBeenCalled()
    unmount()
  })

  it('prefers the environment camera and stops it when the component closes', async () => {
    const { unmount } = render(
      <BarcodeFoodModal onAddFood={vi.fn()} onRegisterFoodNow={vi.fn()} />,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Escanear con cámara' }))

    await screen.findByRole('button', { name: 'Detener cámara' })
    expect(scannerMocks.start).toHaveBeenCalledWith(
      { facingMode: 'environment' },
      expect.objectContaining({ fps: 10 }),
      expect.any(Function),
      expect.any(Function),
    )
    unmount()
    await waitFor(() => expect(scannerMocks.stop).toHaveBeenCalled())
    expect(scannerMocks.clear).toHaveBeenCalled()
  })
})
