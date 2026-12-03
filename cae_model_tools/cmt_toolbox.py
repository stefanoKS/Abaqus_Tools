"""Toolbox commands and their English and Japanese help text."""


def toolbox_commands(japanese):
    def command(key, modules, en_name, en_help, ja_name, ja_help):
        label = ja_name if japanese else en_name
        descriptions = (ja_help, en_help) if japanese else (en_help, ja_help)
        return key, label, "\n".join(descriptions), modules

    return (
        command("implicit_steps", ("Assembly",),
                "Generate Implicit Steps", "Create a sequence of implicit dynamics steps.",
                "陰解法ステップを作成", "動的陰解法のステップを指定した数だけ作成します。"),
        command("explicit_steps", ("Assembly",),
                "Generate Explicit Steps", "Create explicit dynamics steps with mass scaling.",
                "陽解法ステップを作成", "指定した安定時間増分を目標に、質量スケーリングを適用した陽解法ステップを作成します。"),
        command("create_rp", ("Part",),
                "Create Part Reference Point", "Pick a location to create a reference point on the current part.",
                "参照点を作成", "現在のパート上で位置を選び、参照点を作成します。"),
        command("rename_rp", ("Part",),
                "Rename Part Reference Point", "Rename the current part's reference point to RP_<part name>.",
                "参照点の名前を変更", "現在のパートの参照点を「RP_パート名」に変更します。"),
        command("edit_parts", ("Part",),
                "Edit Multiple Parts", "Change the type or modeling space of the selected parts.",
                "パートを一括編集", "選択した複数のパートのタイプやモデリング空間をまとめて変更します。"),
        command("create_job", ("Assembly",),
                "Create Model Job", "Create an analysis job named after the active model.",
                "解析ジョブを作成", "現在のモデルと同じ名前の解析ジョブを作成します。"),
        command("mesh_all", ("Part", "Assembly"),
                "Mesh All Parts", "Mesh all parts using separate seed sizes for surfaces and solids.",
                "全パートのメッシュを生成", "面とソリッドに別々のシード寸法を指定して、各パートのメッシュを生成します。"),
        command("empty_sets", ("Assembly",),
                "Create Numbered Empty Sets", "Create numbered sets, optionally filling them with matching reference points.",
                "連番のセットを作成", "連番のセットを作成します。対応する参照点をセットに登録することもできます。"),
        command("empty_bcs", ("Load",),
                "Create Numbered Blank BCs", "Create suppressed displacement/rotation boundary conditions with optional set and CSYS links.",
                "連番の境界条件を作成", "変位・回転を未指定にした境界条件を抑制状態で作成します。セットや局所座標系も指定できます。"),
        command("copy_bcs", ("Assembly", "Load"),
                "Copy BC Properties", "Choose a region, coordinate system, individual components or other settings to copy to selected BCs.",
                "境界条件の設定をコピー", "領域、座標系、個別の成分値など、チェックした項目を選択した境界条件にコピーします。"),
        command("clip_bcs", ("Assembly",),
                "Move Clips to Targets", "Create displacement boundary conditions from matching pairs of numbered node sets.",
                "クリップを目標位置に移動", "同じ番号の節点セットを組み合わせ、クリップを目標位置に移動する変位境界条件を作成します。"),
        command("friction_properties", ("Interaction",),
                "Create Friction Properties", "Create contact properties F03, F07 and F09 with friction coefficients 0.3, 0.7 and 0.9.",
                "摩擦特性を作成", "摩擦係数がそれぞれ 0.3、0.7、0.9 の接触特性 F03、F07、F09 を作成します。"),
        command("library_sections", ("Property",),
                "Import Materials and Solid Sections", "Import checked library materials and create matching homogeneous solid sections.",
                "材料と均質ソリッド断面を読み込み", "ライブラリで選んだ材料を読み込み、各材料と同じ名前の均質ソリッド断面を作成します。"),
        command("plot_ur", ("Visualization",),
                "Plot Motion and Reactions", "Compare or combine node sets and project U, UR, RF or RM onto local axes.",
                "変位・回転と反力・反モーメントをプロット", "複数の節点セットを比較・集計し、局所軸に投影した変位や反力などをプロットします。"),
        command("export_ur", ("Visualization",),
                "Export Motion and Reactions to Excel", "Export selected curves to Excel at a fixed interval along the projected X axis.",
                "変位・回転と反力・反モーメントを Excel に出力", "選択した曲線を投影後の横軸に沿って一定間隔で補間し、Excel に出力します。"),
    )
