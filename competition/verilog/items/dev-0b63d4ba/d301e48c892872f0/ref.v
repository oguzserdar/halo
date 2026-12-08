module block_1f4414 (
    input clk,
    input rst_n,
    input [1:0] x,
    output [1:0] y
);
  reg [1:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 2'd0;
    else
      case (st)
        2'd0: case (x) 2'd0: st <= 2'd1; 2'd1: st <= 2'd3; 2'd2: st <= 2'd2; 2'd3: st <= 2'd1; endcase
        2'd1: case (x) 2'd0: st <= 2'd1; 2'd1: st <= 2'd0; 2'd2: st <= 2'd1; 2'd3: st <= 2'd1; endcase
        2'd2: case (x) 2'd0: st <= 2'd2; 2'd1: st <= 2'd0; 2'd2: st <= 2'd0; 2'd3: st <= 2'd1; endcase
        2'd3: case (x) 2'd0: st <= 2'd0; 2'd1: st <= 2'd1; 2'd2: st <= 2'd0; 2'd3: st <= 2'd3; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 2'd3;
      2'd1: o = 2'd1;
      2'd2: o = 2'd2;
      2'd3: o = 2'd1;
      default: o = 2'd0;
    endcase
  end
  assign y = o;
endmodule
