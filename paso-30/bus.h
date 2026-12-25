// Candado del bus I2C, desde el paso 25.
// Wire protege cada envío suelto, pero no la lectura de la respuesta
// ni una operación de varios pasos. Desde que la tarea de marcha también
// lee sensores, cada operación completa va con este candado.
#pragma once
#include <Arduino.h>

SemaphoreHandle_t candadoBus = nullptr;

// Se llama en setup, antes de usar el bus
void crearCandadoBus() { candadoBus = xSemaphoreCreateRecursiveMutex(); }

// "CandadoBus candado;" lo coge y lo suelta al salir del bloque
struct CandadoBus {
  CandadoBus() { xSemaphoreTakeRecursive(candadoBus, portMAX_DELAY); }
  ~CandadoBus() { xSemaphoreGiveRecursive(candadoBus); }
};
