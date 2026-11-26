-- Word: cada gráfico va en dos versiones (.movil y .impresion); se deja solo la de impresión.
function Image(img)
  if img.classes:includes("movil") then return {} end
  return img
end
