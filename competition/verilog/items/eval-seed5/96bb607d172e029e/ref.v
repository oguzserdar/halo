module unit_988812 (
    input clk,
    input rst_n,
    input [1:0] a,
    output [2:0] q
);
  reg [1:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 2'd0;
    else
      case (st)
        2'd0: case (a) 2'd0: st <= 2'd2; 2'd1: st <= 2'd2; 2'd2: st <= 2'd2; 2'd3: st <= 2'd1; endcase
        2'd1: case (a) 2'd0: st <= 2'd3; 2'd1: st <= 2'd3; 2'd2: st <= 2'd2; 2'd3: st <= 2'd2; endcase
        2'd2: case (a) 2'd0: st <= 2'd0; 2'd1: st <= 2'd0; 2'd2: st <= 2'd0; 2'd3: st <= 2'd0; endcase
        2'd3: case (a) 2'd0: st <= 2'd3; 2'd1: st <= 2'd3; 2'd2: st <= 2'd2; 2'd3: st <= 2'd3; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 3'd3;
      2'd1: o = 3'd6;
      2'd2: o = 3'd1;
      2'd3: o = 3'd2;
      default: o = 3'd0;
    endcase
  end
  assign q = o;
endmodule
