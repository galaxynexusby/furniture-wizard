# Standalone SketchUp Ruby BOM extractor.
# Run inside SketchUp Ruby Console (or load via MCP) to inspect all ComponentInstances
# tagged with 'furniture_bom' (or OpenCutList materials) and export active_bom.json.
require 'json'
require 'sketchup.rb'

module FurnitureBOMExtractor
  extend self

  BOM_DICT = 'furniture_bom'.freeze
  OCL_DICT = 'ladb_opencutlist'.freeze

  def collect_instances(entities, parent_tr = Geom::Transformation.new, acc = [])
    entities.each do |ent|
      if ent.is_a?(Sketchup::ComponentInstance)
        world_tr = parent_tr * ent.transformation
        defn = ent.definition
        code = ent.get_attribute(BOM_DICT, 'code') || defn.get_attribute(BOM_DICT, 'code')
        role = ent.get_attribute(BOM_DICT, 'role') || defn.get_attribute(BOM_DICT, 'role')
        if code && role != 'visual_only'
          bb = defn.bounds
          # Local bounds in mm: X=length, Y=width, Z=thickness
          acc << {
            'code' => code,
            'name' => defn.get_attribute(BOM_DICT, 'name') || ent.name,
            'role' => role || 'panel',
            'instance_id' => ent.get_attribute(BOM_DICT, 'instance_id') || ent.name,
            'layer_index' => ent.get_attribute(BOM_DICT, 'layer_index') || 1,
            'material_id' => defn.get_attribute(BOM_DICT, 'material_id'),
            'material_name' => ent.material ? ent.material.display_name : nil,
            'ocl_material_type' => ent.material ? ent.material.get_attribute(OCL_DICT, 'type') : nil,
            'local_mm' => [
              bb.width.to_mm.round(2),
              bb.height.to_mm.round(2),
              bb.depth.to_mm.round(2)
            ],
            'edges' => {
              'x1' => defn.get_attribute(BOM_DICT, 'edge_x1') || 'none',
              'x2' => defn.get_attribute(BOM_DICT, 'edge_x2') || 'none',
              'y1' => defn.get_attribute(BOM_DICT, 'edge_y1') || 'none',
              'y2' => defn.get_attribute(BOM_DICT, 'edge_y2') || 'none'
            },
            'gluing36' => !!defn.get_attribute(BOM_DICT, 'gluing36'),
            'qty' => 1,
            'pid' => ent.persistent_id
          }
        end
        collect_instances(defn.entities, world_tr, acc)
      elsif ent.is_a?(Sketchup::Group)
        next if ent.layer && ent.layer.name == 'Visual_Only'
        collect_instances(ent.entities, parent_tr * ent.transformation, acc)
      end
    end
    acc
  end

  def export_active_model(output_path)
    model = Sketchup.active_model
    items = collect_instances(model.entities)
    panels = items.select { |i| i['role'] != 'hardware' }
    hardware = items.select { |i| i['role'] == 'hardware' }
    payload = {
      'model_path' => model.path,
      'model_title' => model.title,
      'panel_instances_count' => panels.length,
      'hardware_instances_count' => hardware.length,
      'panels' => panels,
      'hardware' => hardware
    }
    File.write(output_path, JSON.pretty_generate(payload), encoding: 'UTF-8')
    payload
  end
end
