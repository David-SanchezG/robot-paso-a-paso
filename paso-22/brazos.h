// Secuencias de los brazos del paso 22
#pragma once

struct PosturaBrazos {
  float izquierdo, derecho;     // grados desde abajo
  unsigned long espera;         // ms parado al llegar
};

const PosturaBrazos SALUDAR[] = {
  {110, 0, 0}, {70, 0, 0}, {110, 0, 0}, {70, 0, 0}, {0, 0, 0}
};
const PosturaBrazos LEVANTAR[] = {
  {120, 120, 1500}, {0, 0, 0}
};
