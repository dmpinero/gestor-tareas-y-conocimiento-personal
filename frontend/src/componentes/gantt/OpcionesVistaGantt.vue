<script setup lang="ts">
import { Eye } from '@lucide/vue'

import { Button } from '@/componentes/ui/button'
import { Checkbox } from '@/componentes/ui/checkbox'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/componentes/ui/popover'

// «Ver» del editor de Gantt: un desplegable (como «Columnas» en «Mi trabajo»)
// con casillas para elegir qué se dibuja en el diagrama, el % de avance de cada
// tarea y la línea de hoy, y la fecha de esa línea: vacía es el día de hoy; otra
// fecha (pasada o futura) coloca la línea en ese día.
const avance = defineModel<boolean>('avance', { required: true })
const hoy = defineModel<boolean>('hoy', { required: true })
const fechaHoy = defineModel<string>('fechaHoy', { required: true })
</script>

<template>
  <Popover>
    <PopoverTrigger as-child>
      <Button
        type="button"
        variant="outline"
        data-testid="boton-ver-gantt"
        aria-label="Ver opciones del diagrama"
        title="Qué se ve en el diagrama"
      >
        <Eye aria-hidden="true" />Ver
      </Button>
    </PopoverTrigger>
    <PopoverContent align="end" class="w-64 p-2">
      <ul class="space-y-1">
        <li class="flex items-center gap-2 px-2 py-1.5">
          <Checkbox
            id="gantt-ver-avance"
            :model-value="avance"
            @update:model-value="(valor) => (avance = valor === true)"
          />
          <Label for="gantt-ver-avance" class="font-normal">% de avance</Label>
        </li>
        <li class="flex items-center gap-2 px-2 py-1.5">
          <Checkbox
            id="gantt-ver-hoy"
            :model-value="hoy"
            @update:model-value="(valor) => (hoy = valor === true)"
          />
          <Label for="gantt-ver-hoy" class="font-normal">Línea de hoy</Label>
        </li>
      </ul>
      <div class="mt-1 flex flex-col gap-1.5 border-t px-2 pt-2 pb-1">
        <Label for="gantt-fecha-hoy" class="text-muted-foreground text-xs font-normal"
          >Fecha de la línea (vacía: hoy)</Label
        >
        <div class="flex items-center gap-2">
          <Input
            id="gantt-fecha-hoy"
            v-model="fechaHoy"
            type="date"
            class="min-w-0 flex-1"
            :disabled="!hoy"
          />
          <Button
            type="button"
            variant="ghost"
            size="sm"
            :disabled="!hoy || fechaHoy === ''"
            @click="fechaHoy = ''"
            >Usar hoy</Button
          >
        </div>
      </div>
    </PopoverContent>
  </Popover>
</template>
