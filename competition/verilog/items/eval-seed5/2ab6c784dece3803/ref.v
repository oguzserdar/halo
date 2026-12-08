module cell_9df84a (
    input clk,
    input clr,
    input [1:0] sel,
    output [1:0] z
);
  reg [1:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (clr) st <= 2'd0;
    else
      case (st)
        2'd0: case (sel) 2'd0: st <= 2'd0; 2'd1: st <= 2'd1; 2'd2: st <= 2'd2; 2'd3: st <= 2'd2; endcase
        2'd1: case (sel) 2'd0: st <= 2'd1; 2'd1: st <= 2'd2; 2'd2: st <= 2'd2; 2'd3: st <= 2'd0; endcase
        2'd2: case (sel) 2'd0: st <= 2'd2; 2'd1: st <= 2'd1; 2'd2: st <= 2'd1; 2'd3: st <= 2'd0; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 2'd3;
      2'd1: o = 2'd1;
      2'd2: o = 2'd0;
      default: o = 2'd0;
    endcase
  end
  assign z = o;
endmodule
