"""
Migración para añadir soporte de papel adhesivo UVJ.
Ejecutar UNA SOLA VEZ en el entorno de desarrollo.
"""
from app import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    print("🔧 Añadiendo campos a tabla 'productos'...")
    
    columnas_producto = [
        ("formato", "VARCHAR(20) DEFAULT 'rollo' NOT NULL"),
        ("area_por_hoja", "FLOAT DEFAULT 0.0"),
        ("ancho_util_hoja", "FLOAT DEFAULT 0.0"),
    ]
    
    for col_name, col_type in columnas_producto:
        try:
            db.session.execute(text(f"ALTER TABLE productos ADD COLUMN {col_name} {col_type}"))
            db.session.commit()
            print(f"  ✅ productos.{col_name} añadido")
        except Exception as e:
            db.session.rollback()
            if "duplicate column" in str(e).lower() or "already exists" in str(e).lower():
                print(f"  ⏭️  productos.{col_name} ya existía")
            else:
                print(f"  ❌ Error en productos.{col_name}: {e}")
    
    print("🔧 Añadiendo campo a tabla 'archivo_adjunto'...")
    try:
        db.session.execute(text(
            "ALTER TABLE archivo_adjunto ADD COLUMN impresion_tipo VARCHAR(20) DEFAULT 'normal' NOT NULL"
        ))
        db.session.commit()
        print("  ✅ archivo_adjunto.impresion_tipo añadido")
    except Exception as e:
        db.session.rollback()
        if "duplicate column" in str(e).lower() or "already exists" in str(e).lower():
            print("  ⏭️  archivo_adjunto.impresion_tipo ya existía")
        else:
            print(f"  ❌ Error: {e}")
    
    print("\n✅ Migración completada. Puedes borrar este script.")
