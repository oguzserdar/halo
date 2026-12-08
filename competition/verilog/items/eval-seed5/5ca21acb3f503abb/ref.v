module cell_8a9f07 (
    input clk,
    input clr,
    input sel,
    output [1:0] z
);
  reg [1:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (clr) st <= 2'd0;
    else
      case (st)
        2'd0: case (sel) 1'd0: st <= 2'd3; 1'd1: st <= 2'd2; endcase
        2'd1: case (sel) 1'd0: st <= 2'd1; 1'd1: st <= 2'd2; endcase
        2'd2: case (sel) 1'd0: st <= 2'd0; 1'd1: st <= 2'd1; endcase
        2'd3: case (sel) 1'd0: st <= 2'd2; 1'd1: st <= 2'd3; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 2'd0;
      2'd1: o = 2'd2;
      2'd2: o = 2'd1;
      2'd3: o = 2'd3;
      default: o = 2'd0;
    endcase
  end
  assign z = o;
endmodule
