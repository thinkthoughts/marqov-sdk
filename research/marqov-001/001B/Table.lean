import RLTMarqov001B
open RLTMarqov001B
def render (l : List Bool) : String := String.mk (l.map fun b => if b then '1' else '0')
def table : List String :=
  (List.range 11).flatMap fun n => (List.range (2 ^ n)).map fun k => s!"{n} {k} [{render (toBits n k)}]"
#eval IO.FS.writeFile "lean-table.txt" (String.intercalate "\n" table ++ "\n")
