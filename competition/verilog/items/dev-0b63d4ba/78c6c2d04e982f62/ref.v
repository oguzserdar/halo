module cell_162273 (
    input clk,
    input rst_n,
    input [1:0] x,
    output [2:0] y
);
  reg [1:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 2'd0;
    else
      case (st)
        2'd0: case (x) 2'd0: st <= 2'd0; 2'd1: st <= 2'd0; 2'd2: st <= 2'd0; 2'd3: st <= 2'd2; endcase
        2'd1: case (x) 2'd0: st <= 2'd3; 2'd1: st <= 2'd0; 2'd2: st <= 2'd2; 2'd3: st <= 2'd0; endcase
        2'd2: case (x) 2'd0: st <= 2'd3; 2'd1: st <= 2'd1; 2'd2: st <= 2'd0; 2'd3: st <= 2'd2; endcase
        2'd3: case (x) 2'd0: st <= 2'd2; 2'd1: st <= 2'd1; 2'd2: st <= 2'd2; 2'd3: st <= 2'd2; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 3'd7;
      2'd1: o = 3'd6;
      2'd2: o = 3'd0;
      2'd3: o = 3'd6;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule
