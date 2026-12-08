module block_73ac58 (
    input clk,
    input clr_n,
    input sel,
    output [1:0] z
);
  reg [1:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (!clr_n) st <= 2'd0;
    else
      case (st)
        2'd0: case (sel) 1'd0: st <= 2'd1; 1'd1: st <= 2'd1; endcase
        2'd1: case (sel) 1'd0: st <= 2'd2; 1'd1: st <= 2'd1; endcase
        2'd2: case (sel) 1'd0: st <= 2'd2; 1'd1: st <= 2'd0; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 2'd3;
      2'd1: o = 2'd0;
      2'd2: o = 2'd1;
      default: o = 2'd0;
    endcase
  end
  assign z = o;
endmodule
